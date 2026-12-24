import axios from "axios";

export const DEFAULT_TIMEOUT_MS = 30000;
export const AI_TIMEOUT_MS = 300000;

const api = axios.create({
  baseURL: "http://127.0.0.1:8000",
  timeout: DEFAULT_TIMEOUT_MS,
});

// Request interceptor
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("access_token");

    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor
api.interceptors.response.use(
  (response) => {
    return response;
  },
  (error) => {
    const requestUrl = error.config?.url || "";
    const isLoginRequest = requestUrl === "/users/login";

    if (error.response?.status === 401 && !isLoginRequest) {
      localStorage.removeItem("access_token");

      if (window.location.pathname !== "/login") {
        window.location.href = "/login";
      }
    }

    return Promise.reject(error);
  }
);

export default api;
