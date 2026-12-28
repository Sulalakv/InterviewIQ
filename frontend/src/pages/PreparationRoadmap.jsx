import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { getJobs, getJobMatches } from "../api/job";
import {
  generatePreparationRoadmap, getInterviewHistory, getSavedRoadmaps,
  getSavedRoadmap, saveStudySessionCompletion,
} from "../api/interview";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import RoadmapSchedule from "../components/RoadmapSchedule";
import { extractApiError } from "../utils/formatters";
import {
  AlertCircleIcon,
  InfoIcon,
  RefreshIcon,
  RouteIcon,
} from "../components/Icons";

const SAVED_PAGE_SIZE = 20;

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
  const [savedPage, setSavedPage] = useState(null);
  const [savedOffset, setSavedOffset] = useState(0);
  const [savedRefresh, setSavedRefresh] = useState(0);
  const [savedLoading, setSavedLoading] = useState(true);
  const [savedError, setSavedError] = useState("");
  const [openingId, setOpeningId] = useState(null);
  const [updatingSession, setUpdatingSession] = useState(null);
  const [progressError, setProgressError] = useState("");
  const busy = generating || openingId !== null || updatingSession !== null;

  useEffect(() => {
    let active = true;
    const loadSaved = async () => {
      setSavedLoading(true);
      setSavedError("");
      try {
        const data = await getSavedRoadmaps({ offset: savedOffset, limit: SAVED_PAGE_SIZE });
        if (active) setSavedPage(data);
      } catch (err) {
        if (active) {
          setSavedPage(null);
          setSavedError(extractApiError(err, "Unable to load saved roadmaps."));
        }
      } finally {
        if (active) setSavedLoading(false);
      }
    };
    loadSaved();
    return () => { active = false; };
  }, [savedOffset, savedRefresh]);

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

        // Previously cached drafts are not saved plans. Always load
        // persistent plans through the authenticated server endpoints.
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
    setRoadmapResult(null);
    setProgressError("");
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (busy) return;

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
      setProgressError("");
      setSavedOffset(0);
      setSavedRefresh((value) => value + 1);
    } catch (err) {
      setError(
        extractApiError(err, "Unable to generate preparation roadmap.")
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleOpenRoadmap = async (roadmapId) => {
    if (busy || loadingMatches) return;
    setOpeningId(roadmapId);
    setSavedError("");
    setError("");
    setProgressError("");
    try {
      const data = await getSavedRoadmap(roadmapId);
      setMatchId(String(data.match_id));
      setInterviewId(String(data.interview_id ?? ""));
      setDays(data.total_days);
      setMinutesPerDay(data.minutes_per_day);
      setIncludeAiActivities(data.include_ai_activities);
      setHistory(null);
      setHistoryOffset(0);
      setHistoryError("");
      setHistoryRefresh((value) => value + 1);
      setRoadmapResult(data);
    } catch (err) {
      setSavedError(extractApiError(err, "Unable to open the saved roadmap."));
    } finally {
      setOpeningId(null);
    }
  };

  const handleCompletion = async (sessionId, completed) => {
    if (busy || !roadmapResult?.roadmap_id) return;
    const roadmapId = roadmapResult.roadmap_id;
    setUpdatingSession(sessionId);
    setProgressError("");
    try {
      const data = await saveStudySessionCompletion(roadmapId, sessionId, completed);
      setRoadmapResult((previous) =>
        previous?.roadmap_id === roadmapId ? { ...previous, ...data } : previous
      );
      setSavedRefresh((value) => value + 1);
    } catch (err) {
      setProgressError(extractApiError(err, "Unable to save progress. Please reopen the plan to check the latest saved state."));
    } finally {
      setUpdatingSession(null);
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
        <section className="card stack-md">
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div>
              <h2 className="card-title">Saved roadmaps</h2>
              <p className="card-description">
                Open a previous plan and continue tracking your study sessions.
              </p>
            </div>
            <button type="button" className="btn btn-secondary btn-sm"
              disabled={busy || savedLoading}
              onClick={() => setSavedRefresh((value) => value + 1)}>
              <RefreshIcon size={14} /> Refresh
            </button>
          </div>
          {savedError && (
            <div className="alert alert-error" role="alert">{savedError}</div>
          )}
          {savedLoading ? (
            <div className="loading-state"><span className="spinner spinner-sm" /> Loading saved plans...</div>
          ) : !savedPage?.items?.length ? (
            !savedError && <p className="card-description">No saved roadmaps on this page.</p>
          ) : (
            <div className="stack-sm">
              {savedPage.items.map((item) => (
                <div className="criterion-card stack-sm" key={item.roadmap_id}>
                  <div className="row-wrap" style={{ justifyContent: "space-between" }}>
                    <strong>{item.job_title || "Preparation roadmap"}</strong>
                    <span className="badge badge-neutral">Plan #{item.roadmap_id}</span>
                  </div>
                  <p className="card-description">
                    Match #{item.match_id} · {item.total_days} days · {item.minutes_per_day} min/day
                    {item.interview_id ? ` · Interview #${item.interview_id}` : ""}
                    {" · "}{new Date(item.created_at).toLocaleDateString()}
                  </p>
                  {item.resume_filename && <p className="card-description">{item.resume_filename}</p>}
                  <div className="row-wrap" style={{ justifyContent: "space-between" }}>
                    <span className="tabular-nums">
                      {item.progress.completed_sessions}/{item.progress.total_sessions} sessions
                    </span>
                    <strong className="tabular-nums">{item.progress.progress_percent}%</strong>
                  </div>
                  <div className="progress-track" role="progressbar" aria-label="Study completion"
                    aria-valuemin={0} aria-valuemax={100} aria-valuenow={item.progress.progress_percent}>
                    <div className="progress-fill" style={{ width: `${item.progress.progress_percent}%` }} />
                  </div>
                  <div>
                    <button type="button" className="btn btn-secondary btn-sm"
                      disabled={busy || loadingMatches}
                      onClick={() => handleOpenRoadmap(item.roadmap_id)}>
                      {openingId === item.roadmap_id ? "Opening..." :
                        roadmapResult?.roadmap_id === item.roadmap_id ? "Reload saved plan" :
                        item.progress.status === "completed" ? "Review plan" : "Open plan"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
          {!savedLoading && (savedOffset > 0 || savedPage?.has_more) && (
            <div className="row-wrap">
              <button type="button" className="btn btn-secondary btn-sm"
                disabled={busy || savedOffset === 0}
                onClick={() => setSavedOffset(Math.max(0, savedOffset - SAVED_PAGE_SIZE))}>Newer plans</button>
              <button type="button" className="btn btn-secondary btn-sm"
                disabled={busy || !savedPage?.has_more}
                onClick={() => setSavedOffset(savedPage.next_offset)}>Older plans</button>
            </div>
          )}
        </section>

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
                    disabled={busy}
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
                      setProgressError("");
                    }}
                    disabled={busy || historyLoading}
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
                        disabled={busy}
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
                        disabled={busy || historyOffset === 0}
                        onClick={() => setHistoryOffset(Math.max(0, historyOffset - 50))}>
                        Newer sessions
                      </button>
                      <button type="button" className="btn btn-secondary btn-sm"
                        disabled={busy || !history.has_more}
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
                    disabled={busy}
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
                    disabled={busy}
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
                  disabled={busy}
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
                  Every generated plan is saved automatically. Generate a new
                  plan after more mock interview practice to update priorities;
                  earlier plans and their study progress are preserved.
                </div>
              </div>

              <div>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={busy || !ownedMatch}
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
                        ? "Generate a new roadmap"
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
          <div className="stack-md">
            <div className="row-wrap" style={{ justifyContent: "space-between" }}>
              <h2>Saved plan #{roadmapResult.roadmap_id}</h2>
              <span className="badge badge-emerald">
                Match #{roadmapResult.match_id}
              </span>
            </div>
            {progressError && (
              <div className="alert alert-error" role="alert">{progressError}</div>
            )}
            <RoadmapSchedule
              key={roadmapResult.roadmap_id}
              roadmap={roadmapResult.roadmap}
              progress={roadmapResult.progress}
              onCompletion={handleCompletion}
              progressDisabled={busy}
              updatingSession={updatingSession}
            />
          </div>
        )}
      </div>
    </AppLayout>
  );
}

export default PreparationRoadmap;
