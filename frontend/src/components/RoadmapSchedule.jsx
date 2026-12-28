import { useState } from "react";
import {
  ActivityTypeBadge,
  PriorityBadge,
  RequirementStatusBadge,
} from "./StatusBadge";
import {
  AlertTriangleIcon,
  CalendarIcon,
  ClockIcon,
  InfoIcon,
} from "./Icons";
import { formatEnumLabel } from "../utils/formatters";

function RoadmapSchedule({
  roadmap, compact = false, progress = null, onCompletion = null,
  progressDisabled = false, updatingSession = null,
}) {
  const dailyPlan = Array.isArray(roadmap?.daily_plan) ? roadmap.daily_plan : [];
  const priorityTopics = Array.isArray(roadmap?.priority_topics)
    ? roadmap.priority_topics
    : [];
  const unallocated = Array.isArray(roadmap?.unallocated_topics)
    ? roadmap.unallocated_topics
    : [];
  const gen = roadmap?.activity_generation || null;
  const canTrack = !compact && progress && typeof onCompletion === "function";
  const completedIds = new Set(progress?.completed_session_ids || []);

  const [selectedDay, setSelectedDay] = useState(dailyPlan[0]?.day || 1);

  if (!roadmap) return null;

  const activeDayPlan =
    dailyPlan.find((d) => d.day === selectedDay) || dailyPlan[0] || null;

  const warnings = Array.isArray(gen?.warnings) ? gen.warnings : [];
  const fallbackTopics = Array.isArray(gen?.fallback_topics)
    ? gen.fallback_topics
    : [];

  return (
    <div className="stack-lg">
      {/* AI activity generation status / warnings */}
      {!compact && gen && (
        <>
          {gen.status === "deterministic_fallback" && (
            <div className="alert alert-warning" style={{ marginBottom: 0 }}>
              <AlertTriangleIcon size={17} />
              <div className="alert-content">
                <div className="alert-title">
                  Deterministic fallback activities used
                </div>
                <div>
                  AI activity generation was unavailable or did not pass
                  validation, so this schedule uses built-in structured study
                  activities.
                  {warnings.length > 0 && ` ${warnings.join(" ")}`}
                </div>
              </div>
            </div>
          )}

          {gen.status === "partially_enriched" && (
            <div className="alert alert-warning" style={{ marginBottom: 0 }}>
              <AlertTriangleIcon size={17} />
              <div className="alert-content">
                <div className="alert-title">
                  Partially enriched with AI activities
                </div>
                <div>
                  {gen.enriched_topic_count} topic(s) received AI-generated
                  learning tasks.
                  {fallbackTopics.length > 0 &&
                    ` Fallback activities were used for: ${fallbackTopics.join(", ")}.`}
                  {warnings.length > 0 && ` ${warnings.join(" ")}`}
                </div>
              </div>
            </div>
          )}

          {gen.status === "llm_enriched" && (
            <div className="alert alert-success" style={{ marginBottom: 0 }}>
              <InfoIcon size={17} />
              <div className="alert-content">
                <div className="alert-title">
                  Enriched with AI-generated learning activities
                </div>
                <div>
                  {gen.enriched_topic_count} topic(s) tailored using{" "}
                  {gen.model || "the local AI model"}.
                </div>
              </div>
            </div>
          )}

          {gen.status === "not_requested" && (
            <div className="alert alert-neutral" style={{ marginBottom: 0 }}>
              <InfoIcon size={17} />
              <div className="alert-content">
                <div className="alert-title">Standard deterministic schedule</div>
                <div>
                  AI-generated learning activities were turned off. Enable the
                  option when regenerating to request tailored study tasks from
                  the local model.
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {/* Summary metrics */}
      {!compact && (
        <div className="kv-grid">
          <div className="kv-item">
            <span className="kv-label">Total preparation days</span>
            <span className="kv-value tabular-nums">
              {roadmap.total_days} day{roadmap.total_days !== 1 ? "s" : ""}
            </span>
          </div>
          <div className="kv-item">
            <span className="kv-label">Daily study time</span>
            <span className="kv-value tabular-nums">
              {roadmap.minutes_per_day} min / day
            </span>
          </div>
          <div className="kv-item">
            <span className="kv-label">Total study hours</span>
            <span className="kv-value tabular-nums">
              {roadmap.total_study_hours} hrs ({roadmap.total_study_minutes} min)
            </span>
          </div>
          <div className="kv-item">
            <span className="kv-label">Adaptive interview feedback</span>
            <span className="kv-value">
              {roadmap.adaptive_feedback_used ? "Applied" : "Not applied"}
            </span>
          </div>
        </div>
      )}

      {canTrack && (
        <section className="card stack-sm">
          <div className="row-wrap" style={{ justifyContent: "space-between" }}>
            <h2 className="card-title">Study progress</h2>
            <strong className="tabular-nums">{progress.progress_percent}%</strong>
          </div>
          <div className="progress-track" role="progressbar" aria-label="Overall study completion"
            aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress.progress_percent}>
            <div className="progress-fill" style={{ width: `${progress.progress_percent}%` }} />
          </div>
          <p className="card-description tabular-nums">
            {progress.completed_sessions}/{progress.total_sessions} sessions completed ·{" "}
            {progress.completed_minutes}/{progress.total_minutes} minutes
          </p>
          <p className="card-description">Completion is self-reported, not an assessment of competency.</p>
        </section>
      )}

      {/* Daily study schedule */}
      <div className={compact ? "stack-sm" : "card stack-md"}>
        {!compact && (
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div>
              <h2 className="card-title">Daily study schedule</h2>
              <p className="card-description">
                {canTrack
                  ? "Mark completed activities to save your study progress."
                  : "Read-only personalized plan based on requirement priority, resume evidence, and available interview feedback."}
              </p>
            </div>
            {roadmap.planning_explanation && (
              <span className="badge badge-neutral">
                <CalendarIcon size={12} />
                {dailyPlan.length} day{dailyPlan.length !== 1 ? "s" : ""}
              </span>
            )}
          </div>
        )}

        <div className="day-pills" role="tablist" aria-label="Study days">
          {dailyPlan.map((day) => (
            <button
              key={day.day}
              type="button"
              role="tab"
              aria-selected={activeDayPlan?.day === day.day}
              className={`day-pill ${
                activeDayPlan?.day === day.day ? "active" : ""
              }`}
              onClick={() => setSelectedDay(day.day)}
            >
              Day {day.day}{canTrack &&
                ` · ${day.sessions.filter((session) => completedIds.has(session.session_id)).length}/${day.sessions.length}`}
            </button>
          ))}
        </div>

        {activeDayPlan && (
          <div className="stack-sm">
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                fontSize: 13.5,
                fontWeight: 600,
                color: "var(--iq-ink)",
              }}
            >
              <span>Day {activeDayPlan.day} study sessions</span>
              <span className="schedule-session-duration">
                <ClockIcon size={14} />
                {activeDayPlan.total_minutes} min total
              </span>
            </div>

            {activeDayPlan.sessions.map((session, idx) => (
              <div className="schedule-session" key={`${activeDayPlan.day}-${idx}`}>
                <div className="schedule-session-top">
                  <div className="row-wrap">
                    <span className="schedule-session-title">
                      {session.requirement}
                    </span>
                    {session.activity_type && (
                      <ActivityTypeBadge type={session.activity_type} />
                    )}
                    {!compact && session.priority && (
                      <PriorityBadge priority={session.priority} />
                    )}
                    {!compact && session.activity_source && (
                      <span className="badge badge-neutral">
                        {session.activity_source === "llm_generated"
                          ? "AI activity"
                          : "Built-in"}
                      </span>
                    )}
                  </div>

                  <span className="schedule-session-duration">
                    <ClockIcon size={13} />
                    {session.duration_minutes} min
                  </span>
                </div>

                <p className="schedule-session-activity">{session.activity}</p>
                {canTrack && session.session_id && (
                  <label className="roadmap-completion">
                    <input type="checkbox"
                      checked={completedIds.has(session.session_id)}
                      disabled={progressDisabled}
                      onChange={(event) => onCompletion(session.session_id, event.target.checked)}
                    />
                    <span>{updatingSession === session.session_id ? "Saving..." :
                      completedIds.has(session.session_id) ? "Completed" : "Mark as completed"}</span>
                  </label>
                )}

                {!compact && session.completion_criterion && (
                  <div className="schedule-criterion">
                    <strong>Completion criterion:</strong>{" "}
                    {session.completion_criterion}
                  </div>
                )}

                {!compact &&
                  Array.isArray(session.feedback_focus) &&
                  session.feedback_focus.length > 0 && (
                    <div
                      style={{
                        fontSize: 12.5,
                        color: "var(--iq-ink-muted)",
                      }}
                    >
                      <strong>Focus from interview feedback:</strong>{" "}
                      {session.feedback_focus.join(" · ")}
                    </div>
                  )}
              </div>
            ))}
          </div>
        )}

        {!compact && roadmap.planning_explanation && (
          <p className="card-footer-note">{roadmap.planning_explanation}</p>
        )}
      </div>

      {/* Priority topics breakdown */}
      {!compact && priorityTopics.length > 0 && (
        <div className="card stack-md">
          <div className="card-header" style={{ marginBottom: 0 }}>
            <div>
              <h2 className="card-title">Preparation priorities &amp; time allocation</h2>
              <p className="card-description">
                How study time was distributed across assessed job requirements.
              </p>
            </div>
          </div>

          <div className="stack-md">
            {priorityTopics.map((topic) => (
              <div className="criterion-card" key={topic.topic_id}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                    gap: 12,
                    flexWrap: "wrap",
                  }}
                >
                  <div className="row-wrap">
                    <strong style={{ fontSize: 15, color: "var(--iq-ink)" }}>
                      {topic.requirement}
                    </strong>
                    <RequirementStatusBadge status={topic.requirement_status} />
                    <PriorityBadge priority={topic.preparation_priority} />
                    <span className="badge badge-neutral">
                      Job: {formatEnumLabel(topic.job_priority)}
                    </span>
                  </div>

                  <span className="badge badge-emerald tabular-nums">
                    {topic.allocated_minutes} min · {topic.study_sessions}{" "}
                    session{topic.study_sessions !== 1 ? "s" : ""}
                  </span>
                </div>

                {topic.preparation_topic && (
                  <p
                    style={{
                      fontSize: 13.5,
                      color: "var(--iq-ink-secondary)",
                    }}
                  >
                    {topic.preparation_topic}
                  </p>
                )}

                {typeof topic.practice_score === "number" && (
                  <div style={{ fontSize: 12.5, color: "var(--iq-info-ink)" }}>
                    <strong>Adaptive interview practice score:</strong>{" "}
                    {topic.practice_score} / 100
                  </div>
                )}

                {Array.isArray(topic.priority_reasons) &&
                  topic.priority_reasons.length > 0 && (
                    <div className="row-wrap">
                      {topic.priority_reasons.map((reason, rIdx) => (
                        <span className="badge badge-neutral" key={rIdx}>
                          {reason}
                        </span>
                      ))}
                    </div>
                  )}

                {Array.isArray(topic.improvement_steps) &&
                  topic.improvement_steps.length > 0 && (
                    <div
                      style={{
                        background: "var(--iq-info-bg)",
                        border: "1px solid var(--iq-info-border)",
                        borderRadius: "var(--iq-radius-xs)",
                        padding: "10px 12px",
                        fontSize: 13,
                        color: "var(--iq-info-ink)",
                      }}
                    >
                      <strong style={{ display: "block", marginBottom: 4 }}>
                        Adaptive interview feedback
                      </strong>
                      <ul className="clean-list" style={{ color: "inherit", fontSize: 12.5 }}>
                        {topic.improvement_steps.map((step, sIdx) => (
                          <li key={sIdx}>{step}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                {Array.isArray(topic.resume_evidence) &&
                  topic.resume_evidence.length > 0 && (
                    <div className="stack-sm">
                      {topic.resume_evidence.map((ev, eIdx) => (
                        <div className="evidence-item" key={ev.id || eIdx}>
                          <span className="badge badge-emerald evidence-section-pill">
                            {formatEnumLabel(ev.section)}
                          </span>
                          <p>{ev.text}</p>
                        </div>
                      ))}
                    </div>
                  )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Unallocated topics */}
      {!compact && unallocated.length > 0 && (
        <div className="alert alert-warning" style={{ marginBottom: 0 }}>
          <AlertTriangleIcon size={17} />
          <div className="alert-content">
            <div className="alert-title">Unallocated topics</div>
            <div>
              Not enough time was available in this schedule to allocate study
              sessions for: <strong>{unallocated.join(", ")}</strong>. Increase
              days or daily minutes to include them.
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default RoadmapSchedule;
