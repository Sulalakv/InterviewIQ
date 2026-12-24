export const MAX_RESUME_BYTES = 10 * 1024 * 1024;
export const MAX_JOB_DESC_CHARS = 6000;
export const MAX_ANSWER_CHARS = 2500;

export const ALLOWED_RESUME_MIME = {
  ".pdf": "application/pdf",
  ".docx":
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
};

/**
 * Extracts a friendly user-facing error message from an Axios error.
 * Handles FastAPI string details, Pydantic 422 arrays, timeouts, and network errors.
 */
export function extractApiError(error, fallback = "Something went wrong. Please try again.") {
  if (!error) return fallback;

  if (error.code === "ECONNABORTED" || /timeout/i.test(error.message || "")) {
    return "The request timed out while waiting for the server. Local AI processing can take longer than usual—please try again.";
  }

  if (error.response) {
    const { status, data } = error.response;
    const detail = data?.detail;

    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }

    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((item) => {
          const field = Array.isArray(item.loc)
            ? item.loc.slice(1).join(".")
            : "";
          const msg = item.msg || "Invalid value";
          return field ? `${field}: ${msg}` : msg;
        })
        .join("; ");
    }

    if (status === 413) {
      return "The uploaded file exceeds the 10 MB limit.";
    }
    if (status === 503) {
      return "The local AI service is currently unavailable. Please confirm Ollama is running and try again.";
    }
    if (status === 404) {
      return "The requested item was not found.";
    }
    if (status >= 500) {
      return "The server encountered an error. Please try again in a moment.";
    }

    return fallback;
  }

  return "Unable to connect to the server. Make sure the InterviewIQ backend is running and try again.";
}

export function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export function formatDateTime(value) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatFileSize(bytes) {
  if (typeof bytes !== "number" || bytes < 0) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function getFileExtension(filename = "") {
  const idx = filename.lastIndexOf(".");
  if (idx === -1) return "";
  return filename.slice(idx).toLowerCase();
}

export function validateResumeFile(file) {
  if (!file) {
    return "Please select a PDF or DOCX resume file.";
  }

  const ext = getFileExtension(file.name);
  if (!ALLOWED_RESUME_MIME[ext]) {
    return "Only PDF (.pdf) and Word (.docx) files are supported.";
  }

  if (file.size === 0) {
    return "The selected file is empty. Please choose a valid resume.";
  }

  if (file.size > MAX_RESUME_BYTES) {
    return `File size (${formatFileSize(file.size)}) exceeds the 10 MB upload limit.`;
  }

  const expectedMime = ALLOWED_RESUME_MIME[ext];
  if (file.type && file.type !== expectedMime) {
    return `The browser reported an unexpected file type (${file.type}) for this ${ext.toUpperCase()} file. Please save it as a standard PDF or DOCX and try again.`;
  }

  return "";
}

export function getInitials(name = "") {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "IQ";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export function formatEnumLabel(value = "") {
  if (!value) return "";
  return value
    .replace(/_/g, " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

/**
 * User-scoped localStorage cache for interview session IDs created or opened
 * in this browser (the backend does not yet provide a list-interviews endpoint).
 */
function interviewCacheKey(userId) {
  return `interviewiq_recent_interviews_u_${userId || "default"}`;
}

export function getRecentInterviewRefs(userId) {
  try {
    const raw = localStorage.getItem(interviewCacheKey(userId));
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

export function saveRecentInterviewRef(userId, entry) {
  if (!entry || !entry.interview_id) return;
  try {
    const existing = getRecentInterviewRefs(userId);
    const filtered = existing.filter(
      (item) => Number(item.interview_id) !== Number(entry.interview_id)
    );
    const next = [
      {
        interview_id: Number(entry.interview_id),
        match_id: entry.match_id ? Number(entry.match_id) : null,
        job_title: entry.job_title || "",
        company: entry.company || "",
        total_questions:
          typeof entry.total_questions === "number"
            ? entry.total_questions
            : null,
        answered_count:
          typeof entry.answered_count === "number"
            ? entry.answered_count
            : null,
        created_at: entry.created_at || new Date().toISOString(),
      },
      ...filtered,
    ].slice(0, 20);
    localStorage.setItem(interviewCacheKey(userId), JSON.stringify(next));
  } catch {
    // Ignore storage quota or privacy-mode errors.
  }
}

/**
 * Reads the last non-persisted roadmap generated during the current browser tab
 * session so navigating between Job Match and Preparation Roadmap feels seamless.
 * Stored per match ID in sessionStorage only — never treated as backend persistence.
 */
function roadmapSessionKey(matchId) {
  return `interviewiq_roadmap_match_${matchId}`;
}

export function getCachedRoadmap(matchId) {
  if (!matchId) return null;
  try {
    const raw = sessionStorage.getItem(roadmapSessionKey(matchId));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setCachedRoadmap(matchId, payload) {
  if (!matchId || !payload) return;
  try {
    sessionStorage.setItem(roadmapSessionKey(matchId), JSON.stringify(payload));
  } catch {
    // Ignore storage errors.
  }
}
