import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { getJobs, getJobMatches } from "../api/job";
import {
  createInterviewSession,
  getInterviewSession,
} from "../api/interview";
import AppLayout from "../components/AppLayout";
import EmptyState from "../components/EmptyState";
import AiLoadingBanner from "../components/AiLoadingBanner";
import {
  extractApiError,
  formatDate,
  getRecentInterviewRefs,
  saveRecentInterviewRef,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  InfoIcon,
  PlayCircleIcon,
  PlayIcon,
} from "../components/Icons";

function Interviews() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialMatchId = searchParams.get("matchId") || "";

  const [currentUser, setCurrentUser] = useState(null);
  const [eligibleMatches, setEligibleMatches] = useState([]);
  const [selectedMatchId, setSelectedMatchId] = useState(initialMatchId);
  const [lookupId, setLookupId] = useState("");

  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);
  const [lookingUp, setLookingUp] = useState(false);
  const [error, setError] = useState("");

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
        if (!initialMatchId && sorted.length > 0) {
          setSelectedMatchId(String(sorted[0].match_id));
        }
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
      const chosenMatch = eligibleMatches.find(
        (m) => String(m.match_id) === String(selectedMatchId)
      );

      saveRecentInterviewRef(currentUser?.id, {
        interview_id: session.interview_id,
        match_id: session.match_id,
        job_title: chosenMatch?.jobTitle || `Match #${session.match_id}`,
        company: chosenMatch?.company || "",
        total_questions: session.total_questions,
        answered_count: session.answered_count,
        created_at: session.created_at,
      });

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
      const linkedMatch = eligibleMatches.find(
        (m) => Number(m.match_id) === Number(session.match_id)
      );

      saveRecentInterviewRef(currentUser?.id, {
        interview_id: session.interview_id,
        match_id: session.match_id,
        job_title: linkedMatch?.jobTitle || `Match #${session.match_id}`,
        company: linkedMatch?.company || "",
        total_questions: session.total_questions,
        answered_count: session.answered_count,
        created_at: session.created_at,
      });

      navigate(`/interviews/${session.interview_id}`);
    } catch (err) {
      setError(extractApiError(err, "Unable to load that interview session."));
    } finally {
      setLookingUp(false);
    }
  };

  const recentRefs = currentUser ? getRecentInterviewRefs(currentUser.id) : [];

  return (
    <AppLayout
      breadcrumbs={[{ label: "Mock interviews" }]}
      title="Mock interviews"
      subtitle="Generate personalized interview questions from an evidence-based job match, answer them honestly, and receive structured AI coaching feedback."
      onUserLoaded={setCurrentUser}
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

            <div className="alert alert-neutral" style={{ marginBottom: 0 }}>
              <InfoIcon size={16} />
              <div className="alert-content">
                The backend does not yet provide an endpoint to list all saved
                interview sessions. Sessions you create or open in this browser
                are bookmarked below for convenience.
              </div>
            </div>
          </div>
        </section>

        {/* Recent Browser-Known Sessions */}
        <section className="card stack-md">
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div>
              <h2 className="card-title">Recent sessions in this browser</h2>
              <p className="card-description">
                Locally bookmarked session IDs on this device (not a server-wide
                history)
              </p>
            </div>
            <span className="badge badge-neutral tabular-nums">
              {recentRefs.length}
            </span>
          </div>

          {recentRefs.length === 0 ? (
            <p className="field-hint">
              No interview sessions have been started or opened in this browser
              yet.
            </p>
          ) : (
            <div className="stack-sm">
              {recentRefs.map((ref) => (
                <div className="list-item list-item-white" key={ref.interview_id}>
                  <div className="list-item-body">
                    <div className="list-item-title">
                      {ref.job_title || `Session #${ref.interview_id}`}
                    </div>
                    <div className="list-item-meta">
                      <span>Session #{ref.interview_id}</span>
                      {ref.match_id && <span>· Match #{ref.match_id}</span>}
                      {ref.company && <span>· {ref.company}</span>}
                      {typeof ref.answered_count === "number" &&
                        typeof ref.total_questions === "number" && (
                          <span>
                            · {ref.answered_count}/{ref.total_questions} answered
                          </span>
                        )}
                      <span>· {formatDate(ref.created_at)}</span>
                    </div>
                  </div>
                  <div className="list-item-actions">
                    {ref.match_id && (
                      <Link
                        to={`/roadmap?matchId=${ref.match_id}&interviewId=${ref.interview_id}`}
                        className="btn btn-ghost btn-sm"
                      >
                        Build roadmap
                      </Link>
                    )}
                    <Link
                      to={`/interviews/${ref.interview_id}`}
                      className="btn btn-primary btn-sm"
                    >
                      Open
                      <ArrowRightIcon size={14} />
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppLayout>
  );
}

export default Interviews;
