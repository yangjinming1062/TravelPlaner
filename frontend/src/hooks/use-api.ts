import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ApiError } from '@/api';
import * as planningApi from '@/api/planning';
import * as userApi from '@/api/user';
import { useSessionToken } from '@/lib/auth';
import { tripDraftKey } from '@/lib/planning-form';
import type {
  PlanningMode,
  PlanningResults,
  TaskList,
  TaskListRequest,
} from '@/types/planning';
import type { PlanningStatus } from '@/constants/planning';
import type { UserInfo, UserProfile } from '@/types/user';

const userInfoKey = ['user', 'info'];
const userProfileKey = ['user', 'profile'];
const userPreferencesKey = ['user', 'preferences'];
const historyKey = ['planning', 'history'];
const statsKey = ['planning', 'stats'];
const statusKey = (mode: PlanningMode, id: number) => [
  'planning',
  'status',
  mode,
  id,
];
const resultKey = (mode: PlanningMode, id: number) => [
  'planning',
  'result',
  mode,
  id,
];

const isActive = (status: PlanningStatus | undefined) =>
  status === 'pending' || status === 'processing';
const isClientError = (error: Error | null) =>
  error instanceof ApiError &&
  error.status != null &&
  error.status >= 400 &&
  error.status < 500;

export const retryQuery = (failureCount: number, error: Error) =>
  failureCount < 2 && !isClientError(error);

export function useUserInfo() {
  const token = useSessionToken();
  return useQuery({
    queryKey: userInfoKey,
    queryFn: ({ signal }) => userApi.getUserInfo(signal),
    enabled: Boolean(token),
    staleTime: 30_000,
  });
}

export function useUserProfile() {
  return useQuery({
    queryKey: userProfileKey,
    queryFn: ({ signal }) => userApi.getUserProfile(signal),
  });
}

export function useUpdateUserProfile() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: userApi.updateUserProfile,
    async onSuccess(user) {
      await Promise.all([
        client.cancelQueries({ queryKey: userInfoKey }),
        client.cancelQueries({ queryKey: userProfileKey }),
      ]);
      client.setQueryData(userInfoKey, user);
      client.setQueryData<UserProfile>(
        userProfileKey,
        (profile) => profile && { ...profile, ...user },
      );
    },
  });
}

export function useUserPreferences() {
  return useQuery({
    queryKey: userPreferencesKey,
    queryFn: ({ signal }) => userApi.getUserPreferences(signal),
    staleTime: 30_000,
  });
}

export function useUpdateUserPreferences() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: userApi.updateUserPreferences,
    async onSuccess(preferences) {
      await Promise.all([
        client.cancelQueries({ queryKey: userPreferencesKey }),
        client.cancelQueries({ queryKey: userInfoKey }),
        client.cancelQueries({ queryKey: userProfileKey }),
      ]);
      client.setQueryData(userPreferencesKey, preferences);
      client.setQueryData<UserInfo>(
        userInfoKey,
        (user) => user && { ...user, preferences_configured: true },
      );
      client.setQueryData<UserProfile>(
        userProfileKey,
        (profile) =>
          profile && {
            ...profile,
            ...preferences,
            preferences_configured: true,
          },
      );
    },
  });
}

export function useCreatePlan() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: planningApi.createPlan,
    onSuccess() {
      void client.invalidateQueries({ queryKey: historyKey });
      void client.invalidateQueries({ queryKey: statsKey });
    },
  });
}

export function useTaskStatus(mode: PlanningMode, id: number) {
  return useQuery({
    queryKey: statusKey(mode, id),
    queryFn: ({ signal }) => planningApi.getTaskStatus(mode, id, signal),
    refetchInterval: (query) =>
      isActive(query.state.data?.status) && !isClientError(query.state.error)
        ? 2_500
        : false,
    refetchIntervalInBackground: true,
    refetchOnWindowFocus: (query) => isActive(query.state.data?.status),
  });
}

export function usePlanResult(
  mode: PlanningMode,
  id: number,
  completed: boolean,
) {
  return useQuery({
    queryKey: resultKey(mode, id),
    queryFn: ({ signal }) => planningApi.getPlanResult(mode, id, signal),
    enabled: completed,
  });
}

export function usePlanningHistory(request: TaskListRequest) {
  return useQuery({
    queryKey: [...historyKey, request],
    queryFn: ({ signal }) => planningApi.listPlans(request, signal),
    refetchInterval: (query) =>
      query.state.data?.data.some((task) => isActive(task.status)) &&
      !isClientError(query.state.error)
        ? 5_000
        : false,
  });
}

export function useUpdateFavorite() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: planningApi.updateFavorite,
    async onSuccess(_, { mode, id, favorite }) {
      const result = resultKey(mode, id);
      await Promise.all([
        client.cancelQueries({ queryKey: result }),
        client.cancelQueries({ queryKey: historyKey }),
      ]);
      client.setQueryData<PlanningResults[PlanningMode]>(
        result,
        (plan) => plan && { ...plan, is_favorite: favorite },
      );
      client.setQueriesData<TaskList>(
        { queryKey: historyKey },
        (list) =>
          list && {
            ...list,
            data: list.data.map((task) =>
              task.id === id && task.planning_type === mode
                ? { ...task, is_favorite: favorite }
                : task,
            ),
          },
      );
      await Promise.all([
        client.invalidateQueries({ queryKey: result }),
        client.invalidateQueries({ queryKey: historyKey }),
        client.invalidateQueries({ queryKey: statsKey }),
      ]);
    },
  });
}

export function useDeletePlan() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: planningApi.deletePlan,
    async onSuccess(_, { mode, id }) {
      client.removeQueries({ queryKey: statusKey(mode, id) });
      client.removeQueries({ queryKey: resultKey(mode, id) });
      client.removeQueries({ queryKey: tripDraftKey(mode, id) });
      void client.invalidateQueries({ queryKey: statsKey });
      await client.invalidateQueries({ queryKey: historyKey });
    },
  });
}

export function usePlanningStats() {
  return useQuery({
    queryKey: statsKey,
    queryFn: ({ signal }) => planningApi.getPlanningStats(signal),
  });
}
