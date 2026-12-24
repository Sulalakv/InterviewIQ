import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getJobs, getJobMatches } from "../api/job";
import { generatePreparationRoadmap } from "../api/interview";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import RoadmapSchedule from "../components/RoadmapSchedule";
import {
  extractApiError,
  getCachedRoadmap,
  getRecentInterviewRefs,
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

  const [currentUser, setCurrentUser] = useState(null);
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

  useEffect(() => {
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

        setMatches(sorted);
        const chosen =
          initialMatchId || (sorted[0] ? String(sorted[0].match_id) : "");
        setMatchId(chosen);

        if (chosen) {
          const cached = getCachedRoadmap(chosen);
          if (cached) {
            setRoadmapResult(cached);
          }
        }
      } catch (err) {
        setError(extractApiError(err, "Unable to load eligible job matches."));
      } finally {
        setLoadingMatches(false);
      }
    };

    loadEligibleMatches();
  }, [initialMatchId]);

  const handleSelectMatch = (nextMatchId) => {
    setMatchId(nextMatchId);
    setInterviewId("");
    const cached = getCachedRoadmap(nextMatchId);
    setRoadmapResult(cached || null);
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (generating) return;

    const parsedDays = Number.parseInt(days, 10);
    const parsedMinutes = Number.parseInt(minutesPerDay, 10);

    if (!matchId) {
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

  const knownInterviewsForMatch = currentUser
    ? getRecentInterviewRefs(currentUser.id).filter(
        (ref) => Number(ref.match_id) === Number(matchId)
      )
    : [];

  return (
    <AppLayout
      breadcrumbs={[{ label: "Preparation roadmap" }]}
      title="Preparation roadmap"
      subtitle="Build a day-by-day study schedule weighted by requirement priority, resume evidence, and optional mock interview feedback."
      onUserLoaded={setCurrentUser}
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
                    Interview session ID (optional, for adaptive feedback)
                  </label>
                  <input
                    id="roadmap-interview-id"
                    className="input"
                    type="number"
                    min={1}
                    step={1}
                    placeholder="Leave empty or enter a session ID"
                    value={interviewId}
                    onChange={(e) => setInterviewId(e.target.value)}
                    disabled={generating}
                  />
                  {knownInterviewsForMatch.length > 0 && (
                    <div className="row-wrap" style={{ marginTop: 4 }}>
                      <span className="field-hint">Recent for this match:</span>
                      {knownInterviewsForMatch.slice(0, 3).map((ref) => (
                        <button
                          key={ref.interview_id}
                          type="button"
                          className="btn btn-soft btn-sm"
                          style={{ padding: "3px 9px", fontSize: 12 }}
                          onClick={() =>
                            setInterviewId(String(ref.interview_id))
                          }
                        >
                          Use #{ref.interview_id}
                        </button>
                      ))}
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
