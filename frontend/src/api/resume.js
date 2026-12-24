import api, { AI_TIMEOUT_MS } from "./axios";

export const getResumes = async () => {
  const response = await api.get("/resume/");
  return response.data;
};

export const getResumeDetail = async (resumeId) => {
  const response = await api.get(`/resume/${resumeId}`);
  return response.data;
};

export const uploadResume = async (file) => {
  const formData = new FormData();
  formData.append("resume", file);

  const response = await api.post("/resume/upload", formData, {
    timeout: 60000,
  });
  return response.data;
};

export const analyzeResume = async (resumeId) => {
  const response = await api.post(
    `/resume/${resumeId}/analyze`,
    {},
    { timeout: AI_TIMEOUT_MS }
  );
  return response.data;
};

export const getResumeAnalysis = async (resumeId) => {
  const response = await api.get(`/resume/${resumeId}/analysis`);
  return response.data;
};
