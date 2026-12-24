import ScoreRing from "./ScoreRing";
import { CriterionStatusBadge } from "./StatusBadge";
import { InfoIcon, LightbulbIcon } from "./Icons";

function AnswerFeedbackCard({ evaluation, submittedAnswer, answeredAt }) {
  if (!evaluation) return null;

  const isClarification =
    evaluation.answer_mode === "no_direct_experience" ||
    evaluation.analysis_type === "interview_experience_clarification";

  const hasNumericScore =
    !isClarification &&
    typeof evaluation.practice_score === "number" &&
    Number.isFinite(evaluation.practice_score);

  const assessments = Array.isArray(evaluation.criterion_assessments)
    ? evaluation.criterion_assessments
    : [];

  const improvementSteps = Array.isArray(evaluation.improvement_steps)
    ? evaluation.improvement_steps
    : [];

  return (
    <div className="card stack-md">
      <div className="card-header" style={{ marginBottom: 4 }}>
        <div>
          <h3 className="card-title">Answer feedback</h3>
          <p className="card-description">
            AI-generated coaching feedback — not an independently verified
            competency measurement.
          </p>
        </div>

        {answeredAt && (
          <span className="badge badge-neutral">
            Saved {new Date(answeredAt).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </span>
        )}
      </div>

      {/* Score or Experience Clarification Header */}
      <div className="match-hero-summary" style={{ marginBottom: 4 }}>
        {hasNumericScore ? (
          <ScoreRing
            value={evaluation.practice_score}
            size={104}
            strokeWidth={9}
            label="Practice"
          />
        ) : (
          <div
            style={{
              padding: "14px 18px",
              borderRadius: "var(--iq-radius-md)",
              background: "var(--iq-info-bg)",
              border: "1px solid var(--iq-info-border)",
              color: "var(--iq-info-ink)",
              maxWidth: 240,
            }}
          >
            <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 2 }}>
              Score status
            </div>
            <div style={{ fontSize: 14, fontWeight: 700, lineHeight: 1.35 }}>
              {isClarification
                ? "Not scored — experience clarification"
                : "Not scored — criteria need review"}
            </div>
          </div>
        )}

        <div className="match-hero-copy">
          <h3>
            {isClarification
              ? "Honest experience clarification"
              : hasNumericScore
              ? `Practice score: ${evaluation.practice_score} / 100`
              : "Review feedback below"}
          </h3>

          <p>{evaluation.summary}</p>

          <div className="match-hero-meta">
            {!isClarification && (
              <>
                <span className="badge badge-neutral">
                  {evaluation.scored_criteria ?? 0} of{" "}
                  {evaluation.total_criteria ?? assessments.length} criteria scored
                </span>
                {evaluation.criteria_needing_review > 0 && (
                  <span className="badge badge-danger">
                    {evaluation.criteria_needing_review} needing review (excluded)
                  </span>
                )}
              </>
            )}
            {evaluation.model && (
              <span className="badge badge-emerald">Model: {evaluation.model}</span>
            )}
          </div>
        </div>
      </div>

      {evaluation.score_explanation && (
        <div className="alert alert-neutral" style={{ marginBottom: 0 }}>
          <InfoIcon size={16} />
          <div className="alert-content">{evaluation.score_explanation}</div>
        </div>
      )}

      {/* Criterion-level assessments */}
      {assessments.length > 0 && (
        <div className="stack-sm">
          <h4 style={{ fontSize: 14.5, fontWeight: 700, color: "var(--iq-ink)" }}>
            Criterion-level assessment
          </h4>
          {assessments.map((item, idx) => (
            <div className="criterion-card" key={item.criterion_id || idx}>
              <div className="criterion-header">
                <div className="criterion-title">{item.criterion}</div>
                <CriterionStatusBadge status={item.status} />
              </div>

              <p
                style={{
                  fontSize: 13.5,
                  color: "var(--iq-ink-secondary)",
                  lineHeight: 1.5,
                }}
              >
                {item.feedback}
              </p>

              {item.answer_quote && item.answer_quote.trim() && (
                <div className="quote-block">
                  <span className="quote-label">Supporting quote from your answer</span>
                  &ldquo;{item.answer_quote}&rdquo;
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Improvement steps */}
      {improvementSteps.length > 0 && (
        <div>
          <h4
            style={{
              fontSize: 14.5,
              fontWeight: 700,
              color: "var(--iq-ink)",
              marginBottom: 8,
            }}
          >
            Recommended improvement steps
          </h4>
          <ul className="clean-list">
            {improvementSteps.map((step, idx) => (
              <li key={idx}>{step}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Follow-up question */}
      {evaluation.follow_up_question && (
        <div className="alert alert-info" style={{ marginBottom: 0 }}>
          <LightbulbIcon size={16} />
          <div className="alert-content">
            <div className="alert-title">Suggested follow-up question</div>
            <div>{evaluation.follow_up_question}</div>
          </div>
        </div>
      )}

      {/* Submitted answer reference */}
      {submittedAnswer && (
        <div>
          <h4
            style={{
              fontSize: 13,
              fontWeight: 600,
              color: "var(--iq-ink-muted)",
              marginBottom: 6,
            }}
          >
            Your submitted answer
          </h4>
          <div
            className="job-description-preview"
            style={{ maxHeight: 140, color: "var(--iq-ink-secondary)" }}
          >
            {submittedAnswer}
          </div>
        </div>
      )}
    </div>
  );
}

export default AnswerFeedbackCard;
