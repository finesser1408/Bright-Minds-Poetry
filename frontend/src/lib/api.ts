import axios from 'axios';

const API_ROOT = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '');
const API_BASE = '/auth';

export const apiClient = axios.create({ baseURL: API_ROOT, withCredentials: true });

export const currentCsrfToken = () => {
  const cookie = document.cookie.split('; ').find((item) => item.startsWith('csrftoken='));
  return cookie ? decodeURIComponent(cookie.slice('csrftoken='.length)) : undefined;
};

export const getCsrfToken = async () => {
  const response = await apiClient.get(`/csrf/`);
  return response.data.csrfToken as string;
};

const csrfHeaders = async () => ({ 'X-CSRFToken': currentCsrfToken() || await getCsrfToken() });

apiClient.interceptors.request.use(async config => {
  if (!['get', 'head', 'options'].includes(config.method || 'get')) {
    config.headers.set(await csrfHeaders());
  }
  return config;
});

export const currentAuthHeaders = () => ({ ...(currentCsrfToken() ? { 'X-CSRFToken': currentCsrfToken()! } : {}) });

export const login = async (identifier: string, password: string) =>
  apiClient.post(`${API_BASE}/login/`, { username: identifier.trim(), password });

export const register = async (data: {
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  password1: string;
  password2: string;
}) => apiClient.post(`${API_BASE}/registration/`, data);

export const verifyEmail = async (key: string) => apiClient.post(`${API_BASE}/registration/verify-email/`, { key });

export const requestPasswordReset = async (email: string) => apiClient.post(`${API_BASE}/forgot-password/`, { email });

export const resetPassword = async (uid: string, token: string, newPassword1: string, newPassword2: string) =>
  apiClient.post(`${API_BASE}/reset-password/`, { uid, token, new_password1: newPassword1, new_password2: newPassword2 });

export const logout = async () => apiClient.post(`${API_BASE}/logout/`, {});

export const getUser = async () => apiClient.get(`${API_BASE}/user/`);

export const fetchPoems = async (author?: string) =>
  apiClient.get(`/poems/`, { params: author ? { author } : undefined });

export const createPoem = async (data: FormData) =>
  apiClient.post(`/poems/`, data);

export const updatePoem = async (id: number, data: FormData) =>
  apiClient.patch(`/poems/${id}/`, data);

export const fetchLikes = async (poemId?: number, author?: string) =>
  apiClient.get(`/likes/`, { params: { ...(poemId ? { poem: poemId } : {}), ...(author ? { poem_author: author } : {}) } });

export const postLike = async (poemId: number, _user?: string) =>
  apiClient.post(`/likes/`, { poem: poemId });

export const fetchComments = async (poemId?: number) =>
  apiClient.get(`/comments/`, { params: poemId ? { poem: poemId } : undefined });

export const postComment = async (poemId: number, _user: string, content: string) =>
  apiClient.post(`/comments/`, { poem: poemId, content });

export const fetchCommunityHighlights = async () => apiClient.get(`/highlights/`);

export const createPublication = (data: FormData) => {
  data.set('item_type', 'publication');
  return apiClient.post('/gallery/', data);
};

export const deleteAccount = (password: string) =>
  apiClient.delete('/auth/account/', { data: { password } });

let refreshing: Promise<unknown> | undefined;

apiClient.interceptors.response.use(response => response, async error => {
  const config = error.config;
  if (error.response?.status !== 401 || !config || config.retried ||
      ['/auth/login/', '/auth/token/refresh/', '/csrf/'].includes(config.url)) {
    throw error;
  }
  config.retried = true;
  refreshing ??= apiClient.post('/auth/token/refresh/', {})
    .finally(() => { refreshing = undefined; });
  await refreshing;
  return apiClient.request(config);
});
