import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('askdocs_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const path = window.location.pathname;
      if (path !== '/login' && path !== '/register') {
        localStorage.removeItem('askdocs_token');
        localStorage.removeItem('askdocs_user');
      }
    }
    return Promise.reject(error);
  }
);

export function getErrorMessage(err, fallback = 'Something went wrong. Please try again.') {
  if (err?.response?.data?.detail) {
    const detail = err.response.data.detail;
    if (typeof detail === 'string') return detail;
    if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join(', ');
  }
  return err?.message || fallback;
}

// Auth
export const authApi = {
  register: (data) => api.post('/auth/register', data),
  login: (data) => api.post('/auth/login', data),
  me: () => api.get('/auth/me'),
  updateProfile: (data) => api.patch('/auth/me', data),
};

// Documents
export const documentsApi = {
  list: () => api.get('/documents'),
  upload: (file, onUploadProgress) => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post('/documents/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
    });
  },
  remove: (documentId) => api.delete(`/documents/${documentId}`),
};

// Chat / RAG
export const chatApi = {
  ask: (payload) => api.post('/chat/ask', payload),
  history: () => api.get('/chat/history'),
  removeConversation: (conversationId) => api.delete(`/chat/${conversationId}`),
};

// Interview Assessment
export const interviewApi = {
  uploadAudio: (file, filename = 'recording.webm') => {
    const formData = new FormData();
    formData.append('file', file, file.name || filename);
    return api.post('/interview/audio', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  uploadVideo: (file, filename = 'recording.webm') => {
    const formData = new FormData();
    formData.append('file', file, file.name || filename);
    return api.post('/interview/video', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
  },
  analyze: (payload) => api.post('/interview/analyze', payload),
  reports: () => api.get('/interview/reports'),
  downloadReport: (reportId) =>
    api.get(`/interview/reports/${reportId}/download`, { responseType: 'blob' }),
  removeReport: (reportId) => api.delete(`/interview/reports/${reportId}`),
};

// Dashboard & Health
export const dashboardApi = {
  stats: () => api.get('/dashboard/stats'),
  health: () => api.get('/health'),
};

export default api;
