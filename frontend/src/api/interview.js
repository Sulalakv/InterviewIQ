import api, { AI_TIMEOUT_MS, DEFAULT_TIMEOUT_MS } from "./axios";

export const createInterviewSession = async (matchId) => {
  const response = await api.post(
    `/jobs/matches/${matchId}/interview`,
    {},
    { timeout: AI_TIMEOUT_MS }
  );
  return response.data;
};

export const getInterviewHistory = async ({
  matchId = null, offset = 0, limit = 20,
} = {}) => {
  const params = { offset, limit };
  if (matchId !== null && matchId !== "") params.match_id = Number(matchId);
  const response = await api.get("/jobs/interviews", { params });
  return response.data;
};

export const getInterviewSession = async (interviewId) => {
  const response = await api.get(`/jobs/interviews/${interviewId}`);
  return response.data;
};

export const submitInterviewAnswer = async (
  interviewId,
  questionId,
  { answer, answer_mode = "standard" }
) => {
  const response = await api.post(
    `/jobs/interviews/${interviewId}/questions/${encodeURIComponent(
      questionId
    )}/answer`,
    {
      answer,
      answer_mode,
    },
    { timeout: AI_TIMEOUT_MS }
  );
  return response.data;
};

/**
 * Generates an adaptive preparation roadmap for a job match.
 * Enforces strict JSON integer/boolean types required by backend PreparationRoadmapRequest.
 */
export const generatePreparationRoadmap = async (
  matchId,
  { days, minutes_per_day, interview_id = null, include_ai_activities = true }
) => {
  const parsedDays = Number.parseInt(days, 10);
  const parsedMinutes = Number.parseInt(minutes_per_day, 10);
  const parsedInterviewId =
    interview_id === null || interview_id === "" || interview_id === undefined
      ? null
      : Number.parseInt(interview_id, 10);

  const payload = {
    days: parsedDays,
    minutes_per_day: parsedMinutes,
    interview_id:
      Number.isInteger(parsedInterviewId) && parsedInterviewId > 0
        ? parsedInterviewId
        : null,
    include_ai_activities: Boolean(include_ai_activities),
  };

  const response = await api.post(
    `/jobs/matches/${matchId}/preparation-roadmap`,
    payload,
    {
      timeout: payload.include_ai_activities
        ? AI_TIMEOUT_MS
        : DEFAULT_TIMEOUT_MS,
    }
  );
  return response.data;
};

export const getSavedRoadmaps = async ({ offset = 0, limit = 20, matchId = null } = {}) => {
  const params = { offset, limit };
  if (matchId !== null && matchId !== "") params.match_id = Number(matchId);
  const response = await api.get("/jobs/preparation-roadmaps", { params });
  return response.data;
};

export const getSavedRoadmap = async (roadmapId) => {
  const response = await api.get(`/jobs/preparation-roadmaps/${roadmapId}`);
  return response.data;
};

export const saveStudySessionCompletion = async (roadmapId, sessionId, completed) => {
  const response = await api.patch(
    `/jobs/preparation-roadmaps/${roadmapId}/sessions/${encodeURIComponent(sessionId)}`,
    { completed }
  );
  return response.data;
};
