import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  getInterviewSession,
  submitInterviewAnswer,
} from "../api/interview";
import { getJob, getJobMatch } from "../api/job";
import AppLayout from "../components/AppLayout";
import AiLoadingBanner from "../components/AiLoadingBanner";
import AnswerFeedbackCard from "../components/AnswerFeedbackCard";
import {
  DifficultyBadge,
  PriorityBadge,
  RequirementStatusBadge,
} from "../components/StatusBadge";
import {
  extractApiError,
  formatEnumLabel,
  MAX_ANSWER_CHARS,
} from "../utils/formatters";
import {
  AlertCircleIcon,
  ArrowLeftIcon,
  CheckCircleIcon,
  ChevronDownIcon,
  ChevronUpIcon,
  LightbulbIcon,
  RouteIcon,
} from "../components/Icons";

function InterviewSession() {
  const { interviewId } = useParams();

  const [session, setSession] = useState(null);
  const [jobTitle, setJobTitle] = useState("");
  const [company, setCompany] = useState("");

  const [activeIndex, setActiveIndex] = useState(0);
  const [draftAnswers, setDraftAnswers] = useState({});
  const [draftModes, setDraftModes] = useState({});
  const [showHint, setShowHint] = useState({});

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [submitError, setSubmitError] = useState("");

  useEffect(() => {
    let active = true;

    const fetchSession = async () => {
      try {
        setLoading(true);
        setSession(null);
        setJobTitle("");
        setCompany("");
        setSubmitError("");
        setShowHint({});
        setDraftAnswers({});
        setDraftModes({});
        setActiveIndex(0);
        const data = await getInterviewSession(interviewId);
        if (!active) return;
        setError("");
        setSession(data);
        const saved = data.answers || {};
        const questionList = Array.isArray(data.questions) ? data.questions : [];
        const firstUnanswered = questionList.findIndex((q) => !saved[q.question_id]);
        setActiveIndex(firstUnanswered >= 0 ? firstUnanswered : 0);
        setDraftAnswers(Object.fromEntries(questionList
          .filter((q) => typeof saved[q.question_id]?.answer === "string")
          .map((q) => [q.question_id, saved[q.question_id].answer])));
        setDraftModes(Object.fromEntries(questionList
          .filter((q) => saved[q.question_id]?.evaluation)
          .map((q) => [q.question_id,
            saved[q.question_id].evaluation.answer_mode === "no_direct_experience" ||
            saved[q.question_id].evaluation.analysis_type === "interview_experience_clarification"
              ? "no_direct_experience" : "standard"])));

        try {
          const matchData = await getJobMatch(data.match_id);
          const jobData = await getJob(matchData.job_id);
          if (!active) return;
          setJobTitle(jobData?.title || "");
          setCompany(jobData?.company || "");
        } catch {
          // Non-blocking metadata lookup
        }
      } catch (err) {
        if (!active) return;
        setError(extractApiError(err, "Unable to load interview session."));
      } finally {
        if (active) setLoading(false);
      }
    };

    fetchSession();
    return () => {
      active = false;
    };
  }, [interviewId]);

  const questions = Array.isArray(session?.questions) ? session.questions : [];
  const answersMap = session?.answers || {};
  const activeQuestion = questions[activeIndex] || null;
  const qId = activeQuestion?.question_id;

  const savedEntry = qId ? answersMap[qId] : null;
  const draftAnswer = qId ? draftAnswers[qId] ?? "" : "";
  const draftMode = qId ? draftModes[qId] || "standard" : "standard";
  const isClarification = draftMode === "no_direct_experience";

  const answeredCount = session?.answered_count ?? Object.keys(answersMap).length;
  const totalQuestions = session?.total_questions ?? questions.length;
  const progressPct =
    totalQuestions > 0 ? Math.round((answeredCount / totalQuestions) * 100) : 0;

  const answerOverLimit = draftAnswer.length > MAX_ANSWER_CHARS;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (submitting || !activeQuestion || !qId) return;

    const trimmed = draftAnswer.trim();
    if (!trimmed) {
      setSubmitError("Please write an answer before submitting.");
      return;
    }

    if (draftAnswer.length > MAX_ANSWER_CHARS) {
      setSubmitError(
        `Your answer must not exceed ${MAX_ANSWER_CHARS.toLocaleString()} characters.`
      );
      return;
    }

    try {
      setSubmitting(true);
      setSubmitError("");

      const result = await submitInterviewAnswer(interviewId, qId, {
        answer: draftAnswer,
        answer_mode: draftMode,
      });

      const nextAnswers = {
        ...answersMap,
        [qId]: {
          answer: result.answer,
          evaluation: result.evaluation,
          answered_at: result.answered_at,
        },
      };

      const nextSession = {
        ...session,
        answers: nextAnswers,
        answered_count: result.answered_count,
      };
      setSession(nextSession);

    } catch (err) {
      setSubmitError(extractApiError(err, "Unable to evaluate your answer."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppLayout
      breadcrumbs={[
        { label: "Mock interviews", to: "/interviews" },
        { label: `Session #${interviewId}` },
      ]}
      title={jobTitle ? `${jobTitle} — Mock interview` : `Mock interview #${interviewId}`}
      subtitle={
        session
          ? `Session #${session.interview_id} · Match #${session.match_id}${
              company ? ` · ${company}` : ""
            } · ${answeredCount} of ${totalQuestions} answered`
          : "Personalized interview practice"
      }
      actions={
        session && (
          <>
            <Link
              to={`/job-matches/${session.match_id}`}
              className="btn btn-secondary"
            >
              <ArrowLeftIcon size={15} />
              Back to match
            </Link>
            <Link
              to={`/roadmap?matchId=${session.match_id}&interviewId=${session.interview_id}`}
              className="btn btn-primary"
            >
              <RouteIcon size={15} />
              Build adaptive roadmap
            </Link>
          </>
        )
      }
    >
      {error && (
        <div className="alert alert-error" role="alert">
          <AlertCircleIcon size={17} />
          <div className="alert-content">{error}</div>
        </div>
      )}

      {loading ? (
        <div className="loading-state">
          <div className="spinner" aria-hidden="true" />
          <span>Loading interview session...</span>
        </div>
      ) : session && activeQuestion ? (
        <div className="interview-layout">
          {/* Left: Question Navigator & Progress */}
          <aside className="card stack-md">
            <div className="stack-sm">
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  fontSize: 13,
                  fontWeight: 600,
                }}
              >
                <span>Interview progress</span>
                <span className="tabular-nums">
                  {answeredCount} / {totalQuestions}
                </span>
              </div>
              <div className="progress-track">
                <div
                  className="progress-fill"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <span className="field-hint">
                Evaluation criteria remain hidden until you submit an answer.
              </span>
            </div>

            <div className="question-nav-list" role="tablist" aria-label="Interview questions">
              {questions.map((q, idx) => {
                const isAnswered = Boolean(answersMap[q.question_id]);
                const isActive = idx === activeIndex;
                return (
                  <button
                    key={q.question_id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    className={`question-nav-btn ${isActive ? "active" : ""}`}
                    onClick={() => {
                      setActiveIndex(idx);
                      setSubmitError("");
                    }}
                  >
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <span className="question-nav-title">
                        Q{idx + 1}: {q.requirement}
                      </span>
                      <span className="question-nav-sub">
                        {formatEnumLabel(q.difficulty)} ·{" "}
                        {formatEnumLabel(q.question_type)}
                      </span>
                    </div>
                    {isAnswered && (
                      <CheckCircleIcon
                        size={16}
                        className="text-success"
                        style={{ color: "var(--iq-primary)" }}
                      />
                    )}
                  </button>
                );
              })}
            </div>
          </aside>

          {/* Right: Active Question & Feedback */}
          <div className="stack-lg">
            <section className="card stack-md">
              <div className="row-wrap" style={{ justifyContent: "space-between" }}>
                <div className="row-wrap">
                  <span className="badge badge-emerald tabular-nums">
                    Question {activeIndex + 1} of {totalQuestions}
                  </span>
                  <DifficultyBadge difficulty={activeQuestion.difficulty} />
                  {activeQuestion.question_type && (
                    <span className="badge badge-neutral">
                      {formatEnumLabel(activeQuestion.question_type)}
                    </span>
                  )}
                  {activeQuestion.priority && (
                    <PriorityBadge priority={activeQuestion.priority} />
                  )}
                  {activeQuestion.requirement_status && (
                    <RequirementStatusBadge
                      status={activeQuestion.requirement_status}
                    />
                  )}
                </div>
              </div>

              <div>
                <div
                  style={{
                    fontSize: 12.5,
                    fontWeight: 600,
                    color: "var(--iq-ink-muted)",
                    marginBottom: 6,
                  }}
                >
                  Target requirement: {activeQuestion.requirement}
                </div>
                <p className="question-prompt-text">
                  {activeQuestion.question}
                </p>
              </div>

              {/* Supporting resume evidence used to frame the question */}
              {Array.isArray(activeQuestion.resume_evidence) &&
                activeQuestion.resume_evidence.length > 0 && (
                  <div className="stack-sm">
                    <span className="quote-label">
                      Context from your resume
                    </span>
                    {activeQuestion.resume_evidence.map((ev, idx) => (
                      <div className="evidence-item" key={ev.id || idx}>
                        <span className="badge badge-emerald evidence-section-pill">
                          {formatEnumLabel(ev.section)}
                        </span>
                        <p>{ev.text}</p>
                      </div>
                    ))}
                  </div>
                )}

              {/* Collapsible preparation hint */}
              {activeQuestion.preparation_hint && (
                <div>
                  <button
                    type="button"
                    className="btn btn-soft btn-sm"
                    onClick={() =>
                      setShowHint((prev) => ({
                        ...prev,
                        [qId]: !prev[qId],
                      }))
                    }
                    aria-expanded={Boolean(showHint[qId])}
                  >
                    <LightbulbIcon size={15} />
                    {showHint[qId]
                      ? "Hide preparation hint"
                      : "Show preparation hint"}
                    {showHint[qId] ? (
                      <ChevronUpIcon size={14} />
                    ) : (
                      <ChevronDownIcon size={14} />
                    )}
                  </button>

                  {showHint[qId] && (
                    <div
                      className="alert alert-info"
                      style={{ marginTop: 10, marginBottom: 0 }}
                    >
                      <LightbulbIcon size={16} />
                      <div className="alert-content">
                        {activeQuestion.preparation_hint}
                      </div>
                    </div>
                  )}
                </div>
              )}

              <hr className="divider" style={{ margin: "6px 0" }} />

              {submitError && (
                <div className="alert alert-error" role="alert" style={{ marginBottom: 0 }}>
                  <AlertCircleIcon size={17} />
                  <div className="alert-content">{submitError}</div>
                </div>
              )}

              {submitting && (
                <AiLoadingBanner
                  title="Evaluating your answer..."
                  description="Reviewing your response against the interview criteria locally. Please wait before submitting again."
                />
              )}

              {/* Answer Form */}
              <form onSubmit={handleSubmit} className="stack-md">
                <label
                  className={`checkbox-row ${isClarification ? "active" : ""}`}
                >
                  <input
                    type="checkbox"
                    checked={isClarification}
                    onChange={(e) =>
                      setDraftModes((prev) => ({
                        ...prev,
                        [qId]: e.target.checked
                          ? "no_direct_experience"
                          : "standard",
                      }))
                    }
                    disabled={submitting}
                  />
                  <div>
                    <strong>
                      I do not have direct experience with this scenario.
                    </strong>
                    <span>
                      Switches to honest experience clarification mode. Feedback
                      will focus on communication and preparation instead of
                      assigning a numeric practice score.
                    </span>
                  </div>
                </label>

                <div className="field">
                  <div className="field-label-row">
                    <label htmlFor={`answer-input-${qId}`}>
                      {isClarification
                        ? "Explain honestly how you would approach it or what related knowledge you have"
                        : "Your answer"}
                    </label>
                    <span
                      className={`field-counter ${
                        answerOverLimit ? "over" : ""
                      }`}
                    >
                      {draftAnswer.length.toLocaleString()} /{" "}
                      {MAX_ANSWER_CHARS.toLocaleString()} chars
                    </span>
                  </div>
                  <textarea
                    id={`answer-input-${qId}`}
                    className="textarea"
                    rows={7}
                    value={draftAnswer}
                    onChange={(e) =>
                      setDraftAnswers((prev) => ({
                        ...prev,
                        [qId]: e.target.value,
                      }))
                    }
                    placeholder={
                      isClarification
                        ? "I haven't worked directly with this yet, but based on my related experience I would approach it by..."
                        : "Write your interview answer clearly using concrete examples or reasoning..."
                    }
                    disabled={submitting}
                    required
                  />
                </div>

                <div
                  className="row-wrap"
                  style={{ justifyContent: "space-between" }}
                >
                  <div className="row-wrap">
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={activeIndex === 0}
                      onClick={() => {
                        setActiveIndex((i) => Math.max(0, i - 1));
                        setSubmitError("");
                      }}
                    >
                      Previous
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      disabled={activeIndex >= totalQuestions - 1}
                      onClick={() => {
                        setActiveIndex((i) =>
                          Math.min(totalQuestions - 1, i + 1)
                        );
                        setSubmitError("");
                      }}
                    >
                      Next question
                    </button>
                  </div>

                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={
                      submitting ||
                      answerOverLimit ||
                      !draftAnswer.trim()
                    }
                  >
                    {submitting ? (
                      <>
                        <span className="spinner spinner-sm" aria-hidden="true" />
                        Evaluating...
                      </>
                    ) : savedEntry ? (
                      "Submit revised answer"
                    ) : (
                      "Submit answer for feedback"
                    )}
                  </button>
                </div>
              </form>
            </section>

            {/* Feedback Card for Saved Evaluation */}
            {savedEntry?.evaluation && (
              <AnswerFeedbackCard
                evaluation={savedEntry.evaluation}
                submittedAnswer={savedEntry.answer}
                answeredAt={savedEntry.answered_at}
              />
            )}
          </div>
        </div>
      ) : null}
    </AppLayout>
  );
}

export default InterviewSession;
