import apiClient from './index';
import type {
  ChangePassword,
  LoginRequest,
  LoginResponse,
  RegisterRequest,
  ResetPasswordRequest,
  UpdateUserProfile,
  UserInfo,
  UserPreferences,
  UserProfile,
} from '@/types/user';

export async function login(request: LoginRequest) {
  return (await apiClient.post<LoginResponse>('/user/login', request)).data;
}

export async function register(request: RegisterRequest) {
  return (await apiClient.post<LoginResponse>('/user/register', request)).data;
}

export async function getUserInfo(signal: AbortSignal) {
  return (await apiClient.get<UserInfo>('/user/info', { signal })).data;
}

export async function getUserProfile(signal: AbortSignal) {
  return (await apiClient.get<UserProfile>('/user/profile', { signal })).data;
}

export async function updateUserProfile(request: UpdateUserProfile) {
  return (await apiClient.put<UserInfo>('/user/profile', request)).data;
}

export async function changePassword(request: ChangePassword) {
  await apiClient.post('/user/password', request);
}

export async function sendResetCode(username: string) {
  return (
    await apiClient.get<{ message: string }>('/user/captcha', {
      params: { username },
    })
  ).data;
}

export async function resetPassword(request: ResetPasswordRequest) {
  return (await apiClient.post<LoginResponse>('/user/reset-password', request))
    .data;
}

export async function getUserPreferences(signal: AbortSignal) {
  return (await apiClient.get<UserPreferences>('/user/preferences', { signal }))
    .data;
}

export async function updateUserPreferences(request: Partial<UserPreferences>) {
  return (await apiClient.put<UserPreferences>('/user/preferences', request))
    .data;
}
