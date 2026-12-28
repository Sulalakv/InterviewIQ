import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getJobs, getJobMatches } from "../api/job";
import { generatePreparationRoadmap, getInterviewHistory } from "../api/interview";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import RoadmapSchedule from "../components/RoadmapSchedule";
import {
  extractApiError,
  getCachedRoadmap,
  setCachedRoadmap,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  InfoIcon,
  RefreshIcon,
  RouteIcon,
} from "../components/Icons";

function PreparationRoadmap() {
  const [searchParams] = useSearchParams();
  const initialMatchId = searchParams.get("matchId") || "";
  const initialInterviewId = searchParams.get("interviewId") || "";

  const [matches, setMatches] = useState([]);

  const [matchId, setMatchId] = useState(initialMatchId);
  const [days, setDays] = useState(7);
  const [minutesPerDay, setMinutesPerDay] = useState(60);
  const [interviewId, setInterviewId] = useState(initialInterviewId);
  const [includeAiActivities, setIncludeAiActivities] = useState(true);

  const [roadmapResult, setRoadmapResult] = useState(null);
  const [loadingMatches, setLoadingMatches] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState(null);
  const [historyOffset, setHistoryOffset] = useState(0);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [historyRefresh, setHistoryRefresh] = useState(0);

  const ownedMatch = matches.some((item) => String(item.match_id) === matchId);

  useEffect(() => {
    if (!ownedMatch || !matchId) return;
    let active = true;
    const loadInterviews = async () => {
      setHistoryLoading(true);
      setHistoryError("");
      try {
        const data = await getInterviewHistory({
          matchId, offset: historyOffset, limit: 50,
        });
        if (!active) return;
        setHistory({ ...data, matchId });
      } catch (err) {
        if (!active) return;
        setHistory(null);
        setHistoryError(extractApiError(err, "Unable to load interviews for this match."));
      } finally {
        if (active) setHistoryLoading(false);
      }
    };
    loadInterviews();
    return () => { active = false; };
  }, [ownedMatch, matchId, historyOffset, historyRefresh]);

  useEffect(() => {
    let active = true;
    const loadEligibleMatches = async () => {
      try {
        setLoadingMatches(true);
        const jobs = await getJobs();
        const safeJobs = Array.isArray(jobs) ? jobs : [];

        const groups = await Promise.all(
          safeJobs.map(async (job) => {
            const list = await getJobMatches(job.id);
            return (Array.isArray(list) ? list : [])
              .filter(
                (m) =>
                  Array.isArray(m.analysis?.requirement_assessments) &&
                  m.analysis.requirement_assessments.length > 0
              )
              .map((m) => ({
                ...m,
                jobTitle: job.title,
                company: job.company,
              }));
          })
        );

        const sorted = groups
          .flat()
          .sort((a, b) => new Date(b.created_at) - new Date(a.created_at));

        if (!active) return;
        setMatches(sorted);
        const validInitialMatch = sorted.some(
          (item) => String(item.match_id) === initialMatchId
        );
        const chosen = validInitialMatch
          ? initialMatchId : (sorted[0] ? String(sorted[0].match_id) : "");
        const linkedInterview = validInitialMatch && /^[1-9][0-9]*$/.test(initialInterviewId)
          ? initialInterviewId : "";
        setMatchId(chosen);
        setInterviewId(linkedInterview);
        setHistory(null);
        setHistoryOffset(0);
        setRoadmapResult(null);

        // Only read local cache after confirming that this match belongs
        // to the signed-in account, and avoid showing another interview's plan.
        if (chosen) {
          const cached = getCachedRoadmap(chosen);
          if (cached && String(cached.match_id) === chosen &&
              String(cached.interview_id ?? "") === linkedInterview) {
            setRoadmapResult(cached);
          }
        }
      } catch (err) {
        if (active) setError(extractApiError(err, "Unable to load eligible job matches."));
      } finally {
        if (active) setLoadingMatches(false);
      }
    };

    loadEligibleMatches();
    return () => { active = false; };
  }, [initialMatchId, initialInterviewId]);

  const handleSelectMatch = (nextMatchId) => {
    setMatchId(nextMatchId);
    setInterviewId("");
    setHistory(null);
    setHistoryOffset(0);
    setHistoryError("");
    const cached = matches.some((item) => String(item.match_id) === nextMatchId)
      ? getCachedRoadmap(nextMatchId) : null;
    setRoadmapResult(cached && String(cached.match_id) === nextMatchId &&
      cached.interview_id == null ? cached : null);
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (generating) return;

    const parsedDays = Number.parseInt(days, 10);
    const parsedMinutes = Number.parseInt(minutesPerDay, 10);

    if (!ownedMatch || !matchId) {
      setError("Please select an evidence-based job match.");
      return;
    }

    if (!Number.isInteger(parsedDays) || parsedDays < 1 || parsedDays > 30) {
      setError("Preparation days must be a whole number between 1 and 30.");
      return;
    }

    if (
      !Number.isInteger(parsedMinutes) ||
      parsedMinutes < 15 ||
      parsedMinutes > 480 ||
      parsedMinutes % 15 !== 0
    ) {
      setError(
        "Daily study duration must be between 15 and 480 minutes in multiples of 15."
      );
      return;
    }

    if (interviewId !== "") {
      const parsedInterview = Number.parseInt(interviewId, 10);
      if (!Number.isInteger(parsedInterview) || parsedInterview <= 0) {
        setError("Optional interview session ID must be a positive whole number.");
        return;
      }
    }

    try {
      setGenerating(true);
      setError("");

      const data = await generatePreparationRoadmap(Number(matchId), {
        days: parsedDays,
        minutes_per_day: parsedMinutes,
        interview_id: interviewId === "" ? null : Number(interviewId),
        include_ai_activities: includeAiActivities,
      });

      setRoadmapResult(data);
      setCachedRoadmap(matchId, data);
    } catch (err) {
      setError(
        extractApiError(err, "Unable to generate preparation roadmap.")
      );
    } finally {
      setGenerating(false);
    }
  };

  const knownInterviewsForMatch = history?.matchId === matchId ? history.items : [];
  const selectedInterviewLoaded = knownInterviewsForMatch.some(
    (item) => String(item.interview_id) === interviewId
  );

  return (
    <AppLayout
      breadcrumbs={[{ label: "Preparation roadmap" }]}
      title="Preparation roadmap"
      subtitle="Build a day-by-day study schedule weighted by requirement priority, resume evidence, and optional mock interview feedback."
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
        </div>
      )}

      {generating && (
        <AiLoadingBanner
          title={
            includeAiActivities
              ? "Generating adaptive roadmap and AI study activities..."
              : "Building deterministic preparation schedule..."
          }
          description={
            includeAiActivities
              ? "Allocating study time and requesting tailored learning tasks from your local AI model. If the model is unavailable, fallback activities will be used automatically."
              : "Calculating your prioritized daily schedule."
          }
        />
      )}

      <div className="stack-lg">
        {/* Configuration Form */}
        <section className="card">
          <div className="card-header">
            <div>
              <h2 className="card-title">Configure your study plan</h2>
              <p className="card-description">
                Schedule constraints: 1–30 days · 15–480 minutes per day in
                multiples of 15
              </p>
            </div>
          </div>

          {loadingMatches ? (
            <div className="loading-state" style={{ padding: "24px 0" }}>
              <div className="spinner" aria-hidden="true" />
              <span>Loading job matches...</span>
            </div>
          ) : matches.length === 0 ? (
            <EmptyState
              icon={<RouteIcon size={22} />}
              title="No evidence-based job matches yet"
              description="Run a job match first so InterviewIQ can build a study schedule from your assessed requirements."
              actions={
                <Link to="/jobs" className="btn btn-primary btn-sm">
                  Go to job matching
                </Link>
              }
            />
          ) : (
            <form onSubmit={handleGenerate} className="stack-md">
              <div className="grid-2">
                <div className="field">
                  <label htmlFor="roadmap-match">Target job match</label>
                  <select
                    id="roadmap-match"
                    className="select"
                    value={matchId}
                    onChange={(e) => handleSelectMatch(e.target.value)}
                    disabled={generating}
                    required
                  >
                    {matches.map((m) => (
                      <option key={m.match_id} value={m.match_id}>
                        {m.jobTitle}
                        {m.company ? ` — ${m.company}` : ""} ({m.match_score}% ·
                        Match #{m.match_id})
                      </option>
                    ))}
                  </select>
                </div>

                <div className="field">
                  <label htmlFor="roadmap-interview-id">
                    Interview feedback (optional)
                  </label>
                  <select
                    id="roadmap-interview-id"
                    className="select"
                    value={interviewId}
                    onChange={(e) => {
                      setInterviewId(e.target.value);
                      setRoadmapResult(null);
                    }}
                    disabled={generating || historyLoading}
                  >
                    <option value="">No interview feedback</option>
                    {interviewId && !selectedInterviewLoaded && (
                      <option value={interviewId}>
                        Session #{interviewId} (selected; verified on generation)
                      </option>
                    )}
                    {knownInterviewsForMatch.map((item) => (
                      <option key={item.interview_id} value={item.interview_id}>
                        Session #{item.interview_id} · {item.answered_count}/{item.total_questions} answered
                        {item.status === "completed" ? " · Completed" : ""}
                      </option>
                    ))}
                  </select>
                  {historyLoading ? (
                    <span className="field-hint">Loading saved interviews...</span>
                  ) : historyError ? (
                    <div className="row-wrap">
                      <span className="field-hint" role="alert">{historyError}</span>
                      <button type="button" className="btn btn-secondary btn-sm"
                        disabled={generating}
                        onClick={() => setHistoryRefresh((value) => value + 1)}>
                        Retry
                      </button>
                    </div>
                  ) : knownInterviewsForMatch.length === 0 && !interviewId ? (
                    <span className="field-hint">
                      No saved interview sessions for this match yet.
                    </span>
                  ) : null}
                  {history?.matchId === matchId && !historyLoading &&
                    (historyOffset > 0 || history.has_more) && (
                    <div className="row-wrap">
                      <button type="button" className="btn btn-secondary btn-sm"
                        disabled={generating || historyOffset === 0}
                        onClick={() => setHistoryOffset(Math.max(0, historyOffset - 50))}>
                        Newer sessions
                      </button>
                      <button type="button" className="btn btn-secondary btn-sm"
                        disabled={generating || !history.has_more}
                        onClick={() => setHistoryOffset(history.next_offset)}>
                        Older sessions
                      </button>
                    </div>
                  )}
                </div>
              </div>

              <div className="grid-2">
                <div className="field">
                  <label htmlFor="roadmap-days">Available preparation days (1–30)</label>
                  <input
                    id="roadmap-days"
                    className="input tabular-nums"
                    type="number"
                    min={1}
                    max={30}
                    step={1}
                    value={days}
                    onChange={(e) => setDays(e.target.value)}
                    disabled={generating}
                    required
                  />
                </div>

                <div className="field">
                  <label htmlFor="roadmap-minutes">
                    Daily study duration in minutes (15–480, step 15)
                  </label>
                  <input
                    id="roadmap-minutes"
                    className="input tabular-nums"
                    type="number"
                    min={15}
                    max={480}
                    step={15}
                    value={minutesPerDay}
                    onChange={(e) => setMinutesPerDay(e.target.value)}
                    disabled={generating}
                    required
                  />
                  <span className="field-hint">
                    Total planned time:{" "}
                    {((Number(days) || 0) * (Number(minutesPerDay) || 0)) / 60}{" "}
                    hours
                  </span>
                </div>
              </div>

              <label
                className={`checkbox-row ${
                  includeAiActivities ? "active" : ""
                }`}
              >
                <input
                  type="checkbox"
                  checked={includeAiActivities}
                  onChange={(e) => setIncludeAiActivities(e.target.checked)}
                  disabled={generating}
                />
                <div>
                  <strong>Include AI-generated learning activities</strong>
                  <span>
                    Uses your local Ollama model to write concrete review,
                    practical, interview, and self-check exercises. Takes longer
                    and automatically falls back to built-in tasks if
                    unavailable.
                  </span>
                </div>
              </label>

              <div
                className="alert alert-neutral"
                style={{ marginBottom: 0 }}
              >
                <InfoIcon size={16} />
                <div className="alert-content">
                  Roadmaps are generated on demand and are not persisted in the
                  database yet. Regenerate any time after completing more mock
                  interview practice to update priorities.
                </div>
              </div>

              <div>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={generating || !matchId}
                >
                  {generating ? (
                    <>
                      <span className="spinner spinner-sm" aria-hidden="true" />
                      Generating roadmap...
                    </>
                  ) : (
                    <>
                      <RefreshIcon size={15} />
                      {roadmapResult
                        ? "Regenerate roadmap"
                        : "Generate preparation roadmap"}
                    </>
                  )}
                </button>
              </div>
            </form>
          )}
        </section>

        {/* Generated Schedule */}
        {roadmapResult?.roadmap && (
          <RoadmapSchedule roadmap={roadmapResult.roadmap} />
        )}
      </div>
    </AppLayout>
  );
}

export default PreparationRoadmap;
