import axios from "axios";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: API_URL,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("meetnote_token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && typeof window !== "undefined") {
      localStorage.removeItem("meetnote_token");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  }
);

export const meetingsApi = {
  list: () => api.get("/meetings/").then((r) => r.data),
  get: (id: string) => api.get(`/meetings/${id}`).then((r) => r.data),
  create: (data: any) => api.post("/meetings/", data).then((r) => r.data),
  join: (id: string) => api.post(`/meetings/${id}/join`).then((r) => r.data),
  end: (id: string, body: any) => api.post(`/meetings/${id}/end`, body).then((r) => r.data),
  transcript: (id: string) => api.get(`/meetings/${id}/transcript`).then((r) => r.data),
};

export const momApi = {
  get: (id: string) => api.get(`/mom/${id}`).then((r) => r.data),
  share: (id: string, body: any) => api.post(`/mom/${id}/share`, body).then((r) => r.data),
  exportUrl: (id: string, fmt: "pdf" | "docx") => `${API_URL}/mom/${id}/export/${fmt}`,
};
