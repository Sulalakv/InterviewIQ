import {
  CheckIcon,
  ClockIcon,
  AlertTriangleIcon,
  InfoIcon,
} from "./Icons";
import { formatEnumLabel } from "../utils/formatters";

export function RequirementStatusBadge({ status }) {
  if (status === "matched") {
    return (
      <span className="badge badge-success">
        <CheckIcon size={12} strokeWidth={2.4} />
        Matched
      </span>
    );
  }
  if (status === "partial") {
    return (
      <span className="badge badge-info">
        <InfoIcon size={12} strokeWidth={2.2} />
        Partial
      </span>
    );
  }
  if (status === "unconfirmed") {
    return (
      <span className="badge badge-warning">
        <ClockIcon size={12} strokeWidth={2.2} />
        Unconfirmed
      </span>
    );
  }
  return (
    <span className="badge badge-neutral">
      {formatEnumLabel(status) || "Unknown"}
    </span>
  );
}

export function PriorityBadge({ priority }) {
  if (priority === "required") {
    return <span className="badge badge-neutral">Required</span>;
  }
  if (priority === "preferred") {
    return <span className="badge badge-emerald">Preferred</span>;
  }
  if (priority === "high") {
    return <span className="badge badge-warning">High priority</span>;
  }
  if (priority === "medium") {
    return <span className="badge badge-info">Medium priority</span>;
  }
  if (priority === "low") {
    return <span className="badge badge-neutral">Low priority</span>;
  }
  return (
    <span className="badge badge-neutral">
      {formatEnumLabel(priority) || "Unspecified"}
    </span>
  );
}

export function CriterionStatusBadge({ status }) {
  if (status === "met") {
    return (
      <span className="badge badge-success">
        <CheckIcon size={12} strokeWidth={2.4} />
        Met
      </span>
    );
  }
  if (status === "partial") {
    return (
      <span className="badge badge-info">
        <InfoIcon size={12} strokeWidth={2.2} />
        Partially met
      </span>
    );
  }
  if (status === "not_demonstrated") {
    return (
      <span className="badge badge-warning">
        <ClockIcon size={12} strokeWidth={2.2} />
        Not demonstrated
      </span>
    );
  }
  if (status === "needs_review") {
    return (
      <span className="badge badge-danger">
        <AlertTriangleIcon size={12} strokeWidth={2.2} />
        Needs review
      </span>
    );
  }
  return (
    <span className="badge badge-neutral">
      {formatEnumLabel(status) || "Pending"}
    </span>
  );
}

export function ActivityTypeBadge({ type }) {
  const map = {
    review: { cls: "badge-info", label: "Review" },
    practical: { cls: "badge-emerald", label: "Practical" },
    interview: { cls: "badge-warning", label: "Interview" },
    self_check: { cls: "badge-neutral", label: "Self-check" },
  };
  const info = map[type] || {
    cls: "badge-neutral",
    label: formatEnumLabel(type) || "Study",
  };
  return <span className={`badge ${info.cls}`}>{info.label}</span>;
}

export function DifficultyBadge({ difficulty }) {
  const map = {
    beginner: "badge-success",
    intermediate: "badge-info",
    advanced: "badge-warning",
  };
  return (
    <span className={`badge ${map[difficulty] || "badge-neutral"}`}>
      {formatEnumLabel(difficulty) || "Standard"}
    </span>
  );
}
