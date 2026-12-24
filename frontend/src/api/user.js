import api from "./axios";

let cachedUser = null;

export const getCachedUser = () => cachedUser;

export const clearCachedUser = () => {
  cachedUser = null;
};

export const getCurrentUser = async ({ force = false } = {}) => {
  if (!force && cachedUser) {
    return cachedUser;
  }
  const response = await api.get("/users/me");
  cachedUser = response.data;
  return response.data;
};

export const registerUser = async ({ name, email, password }) => {
  const response = await api.post("/users/", { name, email, password });
  return response.data;
};
