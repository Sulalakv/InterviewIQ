import { Fragment, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { getJob, getJobMatch } from "../api/job";
import { getResumeDetail } from "../api/resume";
import { createInterviewSession } from "../api/interview";
import AppLayout from "../components/AppLayout";
import ScoreRing from "../components/ScoreRing";
import AiLoadingBanner from "../components/AiLoadingBanner";
import RoadmapSchedule from "../components/RoadmapSchedule";
import {
  PriorityBadge,
  RequirementStatusBadge,
} from "../components/StatusBadge";
import {
  extractApiError,
  formatDate,
  formatEnumLabel,
  getCachedRoadmap,
  getRecentInterviewRefs,
  saveRecentInterviewRef,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowLeftIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  InfoIcon,
  PlayIcon,
  RouteIcon,
} from "../components/Icons";

function JobMatch() {
  const { matchId } = useParams();
  const navigate = useNavigate();

  const [match, setMatch] = useState(null);
  const [job, setJob] = useState(null);
  const [resume, setResume] = useState(null);
  const [currentUser, setCurrentUser] = useState(null);

  const [expandedRow, setExpandedRow] = useState(null);
  const [loading, setLoading] = useState(true);
  const [startingInterview, setStartingInterview] = useState(false);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");

  useEffect(() => {
    let active = true;

    const fetchMatch = async () => {
      try {
        const data = await getJobMatch(matchId);
        if (!active) return;
        setError("");
        setMatch(data);

        const [jobData, resumeData] = await Promise.all([
          getJob(data.job_id).catch(() => null),
          getResumeDetail(data.resume_id).catch(() => null),
        ]);
        if (!active) return;
        setJob(jobData);
        setResume(resumeData);
      } catch (err) {
        if (!active) return;
        setError(extractApiError(err, "Unable to load job match analysis."));
      } finally {
        if (active) setLoading(false);
      }
    };

    fetchMatch();
    return () => {
      active = false;
    };
  }, [matchId]);

  const handleStartInterview = async () => {
    if (startingInterview) return;
    try {
      setStartingInterview(true);
      setActionError("");

      const session = await createInterviewSession(matchId);
      saveRecentInterviewRef(currentUser?.id, {
        interview_id: session.interview_id,
        match_id: session.match_id,
        job_title: job?.title || `Job #${match?.job_id}`,
        company: job?.company || "",
        total_questions: session.total_questions,
        answered_count: session.answered_count,
        created_at: session.created_at,
      });

      navigate(`/interviews/${session.interview_id}`);
    } catch (err) {
      setActionError(
        extractApiError(err, "Unable to generate interview questions.")
      );
    } finally {
      setStartingInterview(false);
    }
  };

  const analysis = match?.analysis || {};
  const assessments = Array.isArray(analysis.requirement_assessments)
    ? analysis.requirement_assessments
    : [];
  const hasRag = assessments.length > 0;

  const matchedCount = assessments.filter((a) => a.status === "matched").length;
  const partialCount = assessments.filter((a) => a.status === "partial").length;
  const unconfirmedCount = assessments.filter(
    (a) => a.status === "unconfirmed"
  ).length;

  // Deduplicated evidence entries across matched/partial assessments
  const evidenceMap = new Map();
  assessments.forEach((a) => {
    if (!Array.isArray(a.resume_evidence)) return;
    a.resume_evidence.forEach((ev) => {
      const key = ev.id || `${ev.section}:${ev.text}`;
      if (!evidenceMap.has(key)) {
        evidenceMap.set(key, ev);
      }
    });
  });
  const citedEvidence = Array.from(evidenceMap.values());

  const cachedRoadmapEntry = getCachedRoadmap(matchId);
  const cachedRoadmap = cachedRoadmapEntry?.roadmap || null;

  const recentForMatch = currentUser
    ? getRecentInterviewRefs(currentUser.id).filter(
        (item) => Number(item.match_id) === Number(matchId)
      )
    : [];
  const latestInterviewRef = recentForMatch[0] || null;

  const pageTitle = job?.title || (match ? `Job #${match.job_id} match` : "Job match");

  return (
    <AppLayout
      breadcrumbs={[
        { label: "Job matching", to: "/jobs" },
        { label: pageTitle },
      ]}
      title={pageTitle}
      subtitle={
        match
          ? `Your interview preparation, based on your resume evidence · ${
              resume?.filename || `Resume #${match.resume_id}`
            }${job?.company ? ` · ${job.company}` : ""} · ${formatDate(
              match.created_at
            )}`
          : "Evidence-based job matching report"
      }
      onUserLoaded={setCurrentUser}
      actions={
        match && hasRag ? (
          <button
            type="button"
            className="btn btn-primary btn-lg"
            onClick={handleStartInterview}
            disabled={startingInterview}
          >
            {startingInterview ? (
              <>
                <span className="spinner spinner-sm" aria-hidden="true" />
                Generating...
              </>
            ) : (
              <>
                <PlayIcon size={15} />
                Start mock interview
              </>
            )}
          </button>
        ) : (
          <Link to="/job-matches" className="btn btn-secondary">
            <ArrowLeftIcon size={15} />
            Back to history
          </Link>
        )
      }
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
        </div>
      )}

      {actionError && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{actionError}</div>
        </div>
      )}

      {startingInterview && (
        <AiLoadingBanner
          title="Generating personalized interview questions..."
          description="Tailoring technical, evidence-based, and gap-preparation questions to this job match using your local AI model."
        />
      )}

      {loading ? (
        <div className="loading-state">
          <div className="spinner" aria-hidden="true" />
          <span>Loading job match report...</span>
        </div>
      ) : match ? (
        <div className="match-layout">
          {/* LEFT COLUMN: Job Match & Resume Evidence */}
          <div className="stack-lg">
            {/* Primary Job Match Card */}
            <section className="card">
              <div className="card-header">
                <div>
                  <h2 className="card-title">Job match</h2>
                  <p className="card-description">
                    {analysis.analysis_type === "rag_evidence_based"
                      ? "Evidence-based RAG requirement assessment"
                      : "Requirement assessment summary"}
                  </p>
                </div>
                {analysis.model && (
                  <span className="badge badge-neutral">
                    Model: {analysis.model}
                  </span>
                )}
              </div>

              <div className="match-hero-summary">
                <ScoreRing
                  value={match.match_score}
                  size={134}
                  strokeWidth={12}
                />

                <div className="match-hero-copy">
                  <h3>Requirement coverage</h3>
                  <p>
                    {hasRag
                      ? `${matchedCount} of ${assessments.length} requirement${
                          assessments.length !== 1 ? "s" : ""
                        } supported${
                          partialCount > 0 ? `, ${partialCount} partial` : ""
                        }${
                          unconfirmedCount > 0
                            ? `, ${unconfirmedCount} unconfirmed`
                            : ""
                        }`
                      : "Coverage based on the assessed job requirements."}
                  </p>
                  <div className="match-hero-meta">
                    <span className="badge badge-success">
                      {matchedCount} matched
                    </span>
                    <span className="badge badge-info">
                      {partialCount} partial
                    </span>
                    <span className="badge badge-warning">
                      {unconfirmedCount} unconfirmed
                    </span>
                  </div>
                </div>
              </div>

              {/* Important honesty disclaimer */}
              <div className="alert alert-neutral" style={{ marginBottom: 18 }}>
                <InfoIcon size={16} />
                <div className="alert-content">
                  <strong>How to read this score:</strong>{" "}
                  {analysis.score_explanation ||
                    "This percentage reflects coverage of assessed requirements from your resume evidence, not the probability of being hired."}{" "}
                  <strong>Unconfirmed skills are not missing skills</strong> — they
                  simply lack explicit evidence in the uploaded resume.
                </div>
              </div>

              {/* Requirements Table (matching reference design) */}
              {hasRag ? (
                <>
                  <div className="table-wrap">
                    <table className="req-table">
                      <thead>
                        <tr>
                          <th>Requirement</th>
                          <th>Priority</th>
                          <th>Status</th>
                          <th aria-label="Expand details" />
                        </tr>
                      </thead>
                      <tbody>
                        {assessments.map((item, idx) => {
                          const isOpen = expandedRow === idx;
                          return (
                            <Fragment key={`${item.requirement}-${idx}`}>
                              <tr
                                className="req-table-row"
                                onClick={() =>
                                  setExpandedRow(isOpen ? null : idx)
                                }
                                aria-expanded={isOpen}
                              >
                                <td className="req-name-cell">
                                  {item.requirement}
                                  <span className="req-kind">
                                    {item.kind || "requirement"}
                                  </span>
                                </td>
                                <td>
                                  <PriorityBadge priority={item.priority} />
                                </td>
                                <td>
                                  <RequirementStatusBadge status={item.status} />
                                </td>
                                <td style={{ width: 36, textAlign: "right" }}>
                                  <button
                                    type="button"
                                    className="btn btn-ghost btn-sm"
                                    style={{ padding: 4 }}
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      setExpandedRow(isOpen ? null : idx);
                                    }}
                                    aria-label={
                                      isOpen
                                        ? `Hide details for ${item.requirement}`
                                        : `Show details for ${item.requirement}`
                                    }
                                  >
                                    {isOpen ? (
                                      <ChevronUpIcon size={16} />
                                    ) : (
                                      <ChevronDownIcon size={16} />
                                    )}
                                  </button>
                                </td>
                              </tr>

                              {isOpen && (
                                <tr className="req-detail-row">
                                  <td colSpan={4}>
                                    <div className="req-detail-grid">
                                      {item.job_quote && (
                                        <div className="quote-block">
                                          <span className="quote-label">
                                            Exact job requirement quote
                                          </span>
                                          &ldquo;{item.job_quote}&rdquo;
                                        </div>
                                      )}

                                      <div>
                                        <span className="quote-label">
                                          Assessment explanation
                                        </span>
                                        <p
                                          style={{
                                            fontSize: 13.5,
                                            color: "var(--iq-ink-secondary)",
                                            lineHeight: 1.55,
                                          }}
                                        >
                                          {item.explanation}
                                        </p>
                                      </div>

                                      {Array.isArray(item.resume_evidence) &&
                                        item.resume_evidence.length > 0 && (
                                          <div className="stack-sm">
                                            <span className="quote-label">
                                              Supporting resume evidence
                                            </span>
                                            {item.resume_evidence.map(
                                              (ev, eIdx) => (
                                                <div
                                                  className="evidence-item"
                                                  key={ev.id || eIdx}
                                                >
                                                  <span className="badge badge-emerald evidence-section-pill">
                                                    {formatEnumLabel(ev.section)}
                                                  </span>
                                                  <p>{ev.text}</p>
                                                </div>
                                              )
                                            )}
                                          </div>
                                        )}

                                      {item.preparation_topic && (
                                        <div
                                          style={{
                                            background: "var(--iq-primary-soft)",
                                            border:
                                              "1px solid var(--iq-primary-border)",
                                            borderRadius: "var(--iq-radius-xs)",
                                            padding: "10px 12px",
                                            fontSize: 13,
                                            color: "var(--iq-primary-ink)",
                                          }}
                                        >
                                          <strong>Preparation recommendation:</strong>{" "}
                                          {item.preparation_topic}
                                        </div>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              )}
                            </Fragment>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <p className="card-footer-note">
                    Click any requirement row to inspect the exact job quote,
                    supporting resume evidence, explanation, and preparation
                    recommendation.
                    {analysis.analysis_scope ? ` ${analysis.analysis_scope}` : ""}
                  </p>
                </>
              ) : (
                <div className="alert alert-warning" style={{ marginBottom: 0 }}>
                  <InfoIcon size={17} />
                  <div className="alert-content">
                    This match was created with an older format that does not
                    include requirement-level evidence. Re-run matching from{" "}
                    <Link to="/jobs" style={{ fontWeight: 600 }}>
                      Job matching
                    </Link>{" "}
                    to unlock mock interviews and adaptive preparation roadmaps.
                  </div>
                </div>
              )}
            </section>

            {/* Skill Summary (when unconfirmed/partial/matched arrays are present) */}
            {(analysis.matched_skills?.length > 0 ||
              analysis.partial_skills?.length > 0 ||
              analysis.unconfirmed_skills?.length > 0) && (
              <section className="card stack-md">
                <h2 className="card-title">Assessed skill breakdown</h2>
                <div className="grid-3">
                  <div>
                    <div
                      style={{
                        fontSize: 12.5,
                        fontWeight: 600,
                        color: "var(--iq-success-ink)",
                        marginBottom: 8,
                      }}
                    >
                      Matched skills
                    </div>
                    {analysis.matched_skills?.length > 0 ? (
                      <div className="tag-list">
                        {analysis.matched_skills.map((s, i) => (
                          <span
                            className="skill-chip skill-chip-emerald"
                            key={i}
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="field-hint">None</p>
                    )}
                  </div>

                  <div>
                    <div
                      style={{
                        fontSize: 12.5,
                        fontWeight: 600,
                        color: "var(--iq-info-ink)",
                        marginBottom: 8,
                      }}
                    >
                      Partially matched
                    </div>
                    {analysis.partial_skills?.length > 0 ? (
                      <div className="tag-list">
                        {analysis.partial_skills.map((s, i) => (
                          <span className="skill-chip skill-chip-info" key={i}>
                            {s}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="field-hint">None</p>
                    )}
                  </div>

                  <div>
                    <div
                      style={{
                        fontSize: 12.5,
                        fontWeight: 600,
                        color: "var(--iq-warning-ink)",
                        marginBottom: 8,
                      }}
                    >
                      Unconfirmed (not missing)
                    </div>
                    {analysis.unconfirmed_skills?.length > 0 ? (
                      <div className="tag-list">
                        {analysis.unconfirmed_skills.map((s, i) => (
                          <span
                            className="skill-chip skill-chip-warning"
                            key={i}
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    ) : (
                      <p className="field-hint">None</p>
                    )}
                  </div>
                </div>
              </section>
            )}

            {/* Resume Evidence Card */}
            <section className="card stack-md">
              <div className="card-header" style={{ marginBottom: 0 }}>
                <div>
                  <h2 className="card-title">Resume evidence</h2>
                  <p className="card-description">
                    {analysis.experience_match || ""}
                    {analysis.experience_match && analysis.project_match
                      ? " "
                      : ""}
                    {analysis.project_match || ""}
                  </p>
                </div>
              </div>

              {citedEvidence.length > 0 ? (
                <div className="stack-sm">
                  {citedEvidence.map((ev, idx) => (
                    <div className="evidence-item" key={ev.id || idx}>
                      <span className="badge badge-emerald evidence-section-pill">
                        {formatEnumLabel(ev.section)}
                      </span>
                      <p>{ev.text}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="field-hint">
                  No resume excerpts were cited for this match.
                </p>
              )}
            </section>

            {/* Preparation Recommendations */}
            {Array.isArray(analysis.recommendations) &&
              analysis.recommendations.length > 0 && (
                <section className="card">
                  <h2 className="card-title" style={{ marginBottom: 12 }}>
                    Preparation recommendations
                  </h2>
                  <ul className="clean-list">
                    {analysis.recommendations.map((rec, idx) => (
                      <li key={idx}>{rec}</li>
                    ))}
                  </ul>
                </section>
              )}
          </div>

          {/* RIGHT COLUMN: Preparation Roadmap + Interview Practice */}
          <div className="stack-lg">
            {/* Preparation Roadmap Preview Card */}
            <section className="card stack-md">
              <div>
                <h2 className="card-title">Preparation roadmap</h2>
                <p className="card-description">
                  {cachedRoadmap
                    ? `${cachedRoadmap.total_days} day${
                        cachedRoadmap.total_days !== 1 ? "s" : ""
                      } · ${cachedRoadmap.total_study_hours} hours`
                    : "Build a personalized daily study plan for this match."}
                </p>
              </div>

              {cachedRoadmap ? (
                <RoadmapSchedule roadmap={cachedRoadmap} compact />
              ) : (
                <p
                  style={{
                    fontSize: 13.5,
                    color: "var(--iq-ink-muted)",
                    lineHeight: 1.55,
                  }}
                >
                  Choose your available days (1–30), daily study duration, and
                  optionally include adaptive feedback from a mock interview.
                </p>
              )}

              <Link
                to={`/roadmap?matchId=${match.match_id}`}
                className="btn btn-secondary btn-block"
              >
                <RouteIcon size={15} />
                {cachedRoadmap
                  ? "View full roadmap"
                  : "Generate preparation roadmap"}
              </Link>
            </section>

            {/* Interview Practice Card */}
            <section className="card stack-md">
              <div>
                <h2 className="card-title">Interview practice</h2>
                <p className="card-description">
                  {latestInterviewRef?.total_questions
                    ? `${latestInterviewRef.total_questions} personalized questions`
                    : "Personalized questions from this job match"}
                </p>
              </div>

              {latestInterviewRef && (
                <div className="stack-sm">
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: 13,
                      color: "var(--iq-ink-muted)",
                    }}
                  >
                    <span>
                      {latestInterviewRef.answered_count ?? 0} of{" "}
                      {latestInterviewRef.total_questions ?? "—"} answered
                    </span>
                    <span>Session #{latestInterviewRef.interview_id}</span>
                  </div>
                  <div className="progress-track">
                    <div
                      className="progress-fill"
                      style={{
                        width: latestInterviewRef.total_questions
                          ? `${Math.min(
                              100,
                              Math.round(
                                ((latestInterviewRef.answered_count ?? 0) /
                                  latestInterviewRef.total_questions) *
                                  100
                              )
                            )}%`
                          : "0%",
                      }}
                    />
                  </div>
                </div>
              )}

              {hasRag ? (
                <div className="grid-2" style={{ gap: 10 }}>
                  {latestInterviewRef ? (
                    <>
                      <Link
                        to={`/interviews/${latestInterviewRef.interview_id}`}
                        className="btn btn-primary"
                      >
                        <PlayIcon size={14} />
                        Resume practice
                      </Link>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={handleStartInterview}
                        disabled={startingInterview}
                      >
                        New session
                      </button>
                    </>
                  ) : (
                    <>
                      <button
                        type="button"
                        className="btn btn-primary"
                        onClick={handleStartInterview}
                        disabled={startingInterview}
                        style={{ gridColumn: "1 / -1" }}
                      >
                        <PlayIcon size={14} />
                        {startingInterview
                          ? "Generating..."
                          : "Begin mock interview"}
                      </button>
                      <Link
                        to={`/interviews?matchId=${match.match_id}`}
                        className="btn btn-secondary"
                        style={{ gridColumn: "1 / -1" }}
                      >
                        Load existing session ID
                      </Link>
                    </>
                  )}
                </div>
              ) : (
                <Link to="/jobs" className="btn btn-secondary btn-block">
                  Re-run job match first
                </Link>
              )}
            </section>
          </div>
        </div>
      ) : null}
    </AppLayout>
  );
}

export default JobMatch;
