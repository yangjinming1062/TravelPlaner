import axios from 'axios';
import { getToken, setToken } from '@/lib/auth';

interface ErrorDetails {
  field: string;
  message: string;
}

interface ErrorResponse {
  message?: string;
  code?: string;
  details?: ErrorDetails[];
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
    readonly code?: string,
    readonly details?: ErrorDetails[],
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const apiClient = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    (import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '/api/v1'),
  timeout: 12_000,
});

apiClient.interceptors.request.use((config) => {
  const token = getToken();
  if (token) config.headers.set('Authorization', `Bearer ${token}`);
  return config;
});

apiClient.interceptors.response.use(undefined, (error: unknown) => {
  if (axios.isCancel(error) || !axios.isAxiosError<ErrorResponse>(error)) {
    return Promise.reject(error);
  }

  const status = error.response?.status;
  const token = getToken();
  if (
    status === 401 &&
    token &&
    error.config?.headers.get('Authorization') === `Bearer ${token}`
  ) {
    setToken(null);
  }

  const data = error.response?.data;
  const fallback = status
    ? '请求失败，请稍后重试。'
    : '无法连接到服务器，请检查网络后重试。';
  return Promise.reject(
    new ApiError(data?.message || fallback, status, data?.code, data?.details),
  );
});

export default apiClient;
