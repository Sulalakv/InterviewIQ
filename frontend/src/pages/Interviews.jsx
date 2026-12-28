import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { getJobs, getJobMatches } from "../api/job";
import {
  createInterviewSession,
  getInterviewSession,
  getInterviewHistory,
} from "../api/interview";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import {
  extractApiError,
  formatDate,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  PlayCircleIcon,
  PlayIcon,
} from "../components/Icons";

function Interviews() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialMatchId = searchParams.get("matchId") || "";

  const [eligibleMatches, setEligibleMatches] = useState([]);
  const [selectedMatchId, setSelectedMatchId] = useState(initialMatchId);
  const [lookupId, setLookupId] = useState("");

  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [lookingUp, setLookingUp] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState({ items: [], has_more: false });
  const [historyOffset, setHistoryOffset] = useState(0);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState("");
  const [historyRefresh, setHistoryRefresh] = useState(0);
  const pageSize = 20;

  useEffect(() => {
    let active = true;
    const loadHistory = async () => {
      setHistoryLoading(true);
      setHistoryError("");
      try {
        const result = await getInterviewHistory({
          offset: historyOffset, limit: pageSize,
        });
        if (!active) return;
        setHistory(result);
        // A page may disappear if its sessions were deleted elsewhere.
        if (result.items.length === 0 && historyOffset > 0) {
          setHistoryOffset(Math.max(0, historyOffset - pageSize));
        }
      } catch (err) {
        if (!active) return;
        setHistory({ items: [], has_more: false });
        setHistoryError(extractApiError(err, "Unable to load saved interviews."));
      } finally {
        if (active) setHistoryLoading(false);
      }
    };
    loadHistory();
    return () => { active = false; };
  }, [historyOffset, historyRefresh]);

  useEffect(() => {
    const loadMatches = async () => {
      try {
        setLoading(true);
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

        setEligibleMatches(sorted);
        setSelectedMatchId(
          sorted.some((item) => String(item.match_id) === initialMatchId)
            ? initialMatchId : (sorted[0] ? String(sorted[0].match_id) : "")
        );
      } catch (err) {
        setError(extractApiError(err, "Unable to load eligible job matches."));
      } finally {
        setLoading(false);
      }
    };

    loadMatches();
  }, [initialMatchId]);

  const handleStart = async (e) => {
    e.preventDefault();
    if (starting || !selectedMatchId) return;

    try {
      setStarting(true);
      setError("");

      const session = await createInterviewSession(Number(selectedMatchId));
      navigate(`/interviews/${session.interview_id}`);
    } catch (err) {
      setError(
        extractApiError(err, "Unable to start mock interview session.")
      );
    } finally {
      setStarting(false);
    }
  };

  const handleLookup = async (e) => {
    e.preventDefault();
    if (lookingUp) return;

    const id = Number.parseInt(lookupId, 10);
    if (!Number.isInteger(id) || id <= 0) {
      setError("Please enter a valid numeric interview session ID.");
      return;
    }

    try {
      setLookingUp(true);
      setError("");
      const session = await getInterviewSession(id);
      navigate(`/interviews/${session.interview_id}`);
    } catch (err) {
      setError(extractApiError(err, "Unable to load that interview session."));
    } finally {
      setLookingUp(false);
    }
  };

  return (
    <AppLayout
      breadcrumbs={[{ label: "Mock interviews" }]}
      title="Mock interviews"
      subtitle="Generate personalized interview questions from an evidence-based job match, answer them honestly, and receive structured AI coaching feedback."
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
        </div>
      )}

      {starting && (
        <AiLoadingBanner
          title="Generating personalized interview questions..."
          description="Creating targeted questions grounded in your job requirements and resume evidence using the local AI model. This may take a minute or two."
        />
      )}

      <div className="stack-lg">
        <section className="grid-2">
          {/* Start new interview */}
          <div className="card stack-md">
            <div>
              <h2 className="card-title">Start a new mock interview</h2>
              <p className="card-description">
                Select any evidence-based job match to generate personalized
                questions.
              </p>
            </div>

            {loading ? (
              <div className="loading-state" style={{ padding: "24px 0" }}>
                <div className="spinner" aria-hidden="true" />
                <span>Loading matches...</span>
              </div>
            ) : eligibleMatches.length === 0 ? (
              <EmptyState
                icon={<PlayCircleIcon size={22} />}
                title="No eligible job matches yet"
                description="Run an evidence-based job match first to generate personalized interview questions."
                actions={
                  <Link to="/jobs" className="btn btn-primary btn-sm">
                    Go to job matching
                  </Link>
                }
              />
            ) : (
              <form onSubmit={handleStart} className="stack-md">
                <div className="field">
                  <label htmlFor="interview-match-select">Job match</label>
                  <select
                    id="interview-match-select"
                    className="select"
                    value={selectedMatchId}
                    onChange={(e) => setSelectedMatchId(e.target.value)}
                    disabled={starting}
                    required
                  >
                    <option value="">Select a job match</option>
                    {eligibleMatches.map((m) => (
                      <option key={m.match_id} value={m.match_id}>
                        {m.jobTitle}
                        {m.company ? ` — ${m.company}` : ""} ({m.match_score}% ·
                        Match #{m.match_id})
                      </option>
                    ))}
                  </select>
                </div>

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={starting || !selectedMatchId}
                >
                  {starting ? (
                    <>
                      <span className="spinner spinner-sm" aria-hidden="true" />
                      Generating questions...
                    </>
                  ) : (
                    <>
                      <PlayIcon size={15} />
                      Start interview session
                    </>
                  )}
                </button>
              </form>
            )}
          </div>

          {/* Load saved session by ID */}
          <div className="card stack-md">
            <div>
              <h2 className="card-title">Load a saved session</h2>
              <p className="card-description">
                Open a previously created interview session using its session ID.
              </p>
            </div>

            <form onSubmit={handleLookup} className="stack-md">
              <div className="field">
                <label htmlFor="interview-id-input">Interview session ID</label>
                <input
                  id="interview-id-input"
                  className="input"
                  type="number"
                  min={1}
                  step={1}
                  placeholder="e.g. 12"
                  value={lookupId}
                  onChange={(e) => setLookupId(e.target.value)}
                  disabled={lookingUp}
                  required
                />
              </div>

              <button
                type="submit"
                className="btn btn-secondary"
                disabled={lookingUp || !lookupId}
              >
                {lookingUp ? "Loading session..." : "Open session"}
              </button>
            </form>

          </div>
        </section>

        <section className="card stack-md">
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div>
              <h2 className="card-title">Saved interviews</h2>
              <p className="card-description">
                Resume your interview sessions from any signed-in device.
                Practice averages cover scored answers only, not verified competency.
              </p>
            </div>
            <button type="button" className="btn btn-secondary btn-sm"
              disabled={historyLoading}
              onClick={() => setHistoryRefresh((value) => value + 1)}>
              Refresh
            </button>
          </div>

          {historyLoading ? (
            <div className="loading-state">
              <div className="spinner" aria-hidden="true" />
              <span>Loading saved interviews...</span>
            </div>
          ) : historyError ? (
            <div className="alert alert-error" role="alert">
              <AlertCircleIcon size={17} />
              <div className="alert-content">{historyError}</div>
            </div>
          ) : history.items.length === 0 ? (
            <EmptyState
              icon={<PlayCircleIcon size={22} />}
              title="No saved interviews yet"
              description="Start a mock interview above to build your practice history."
            />
          ) : (
            <div className="stack-sm">
              {history.items.map((item) => {
                const completed = item.status === "completed";
                const progress = item.total_questions > 0
                  ? Math.round(item.answered_count / item.total_questions * 100) : 0;
                return (
                  <div className="list-item list-item-white" key={item.interview_id}>
                    <div className="list-item-body">
                      <div className="row-wrap">
                        <div className="list-item-title">
                          {item.job_title || `Session #${item.interview_id}`}
                        </div>
                        <span className={`badge ${completed ? "badge-success" :
                          item.status === "in_progress" ? "badge-info" : "badge-neutral"}`}>
                          {completed ? "Completed" :
                            item.status === "in_progress" ? "In progress" : "Not started"}
                        </span>
                      </div>
                      <div className="list-item-meta">
                        <span>Session #{item.interview_id}</span>
                        <span>· Match #{item.match_id}</span>
                        {item.company && <span>· {item.company}</span>}
                        <span>· {formatDate(item.created_at)}</span>
                      </div>
                      {item.resume_filename && (
                        <div className="field-hint" style={{ overflowWrap: "anywhere" }}>
                          {item.resume_filename}
                        </div>
                      )}
                      <div className="stack-sm" style={{ marginTop: 8 }}>
                        <div className="row-wrap">
                          <span className="field-hint tabular-nums">
                            {item.answered_count}/{item.total_questions} answered
                          </span>
                          {item.average_practice_score !== null && (
                            <span className="badge badge-neutral tabular-nums">
                              Avg. practice: {item.average_practice_score}/100
                              ({item.scored_answer_count} scored)
                            </span>
                          )}
                          {item.clarification_count > 0 && (
                            <span className="field-hint">
                              {item.clarification_count} experience clarification(s)
                            </span>
                          )}
                        </div>
                        <div className="progress-track" role="progressbar"
                          aria-label="Interview progress" aria-valuemin={0}
                          aria-valuemax={100} aria-valuenow={progress}>
                          <div className="progress-fill" style={{ width: `${progress}%` }} />
                        </div>
                      </div>
                    </div>
                    <div className="list-item-actions">
                      <Link
                        to={`/roadmap?matchId=${item.match_id}&interviewId=${item.interview_id}`}
                        className="btn btn-ghost btn-sm"
                      >
                        Build roadmap
                      </Link>
                      <Link to={`/interviews/${item.interview_id}`}
                        className="btn btn-primary btn-sm">
                        {completed ? "Review" : item.answered_count > 0 ? "Resume" : "Start"}
                        <ArrowRightIcon size={14} />
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {!historyLoading && !historyError && (historyOffset > 0 || history.has_more) && (
            <div className="row-wrap" style={{ justifyContent: "space-between" }}>
              <button type="button" className="btn btn-secondary btn-sm"
                disabled={historyOffset === 0}
                onClick={() => setHistoryOffset(Math.max(0, historyOffset - pageSize))}>
                Previous
              </button>
              <span className="field-hint">
                {historyOffset + 1}–{historyOffset + history.items.length}
              </span>
              <button type="button" className="btn btn-secondary btn-sm"
                disabled={!history.has_more}
                onClick={() => setHistoryOffset(history.next_offset)}>
                Next
              </button>
            </div>
          )}
        </section>
      </div>
    </AppLayout>
  );
}

export default Interviews;
