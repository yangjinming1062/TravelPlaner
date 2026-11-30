import type { PlanningPreferences } from './planning';

export interface LoginRequest {
  username: string;
  password: string;
}

export interface RegisterRequest extends LoginRequest {
  phone: string;
  email?: string;
}

export interface ResetPasswordRequest extends LoginRequest {
  captcha: string;
}

export interface UserInfo {
  id: string;
  username: string;
  nickname: string;
  email: string;
  phone: string;
  gender: string;
  avatar: string;
  created_at: string;
  preferences_configured: boolean;
}

export interface UserPreferences extends PlanningPreferences {
  display_language: string;
}

export type UserProfile = UserInfo & UserPreferences;

export interface LoginResponse {
  user: UserInfo;
  token: string;
}

export type UpdateUserProfile = Partial<
  Pick<UserInfo, 'nickname' | 'email' | 'phone' | 'gender'>
>;

export interface ChangePassword {
  old: string;
  new: string;
}
