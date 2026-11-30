import apiClient from './index';
import type {
  PlanningMode,
  PlanningResults,
  PlanningStats,
  PlanningSubmission,
  TaskList,
  TaskListRequest,
  TaskStatus,
} from '@/types/planning';

export async function createPlan({ mode, request }: PlanningSubmission) {
  return (await apiClient.post<number>(`/planning/${mode}-tasks`, request))
    .data;
}

export async function getTaskStatus(
  mode: PlanningMode,
  id: number,
  signal: AbortSignal,
) {
  return (
    await apiClient.get<TaskStatus>(`/planning/tasks/${mode}/${id}/status`, {
      signal,
    })
  ).data;
}

export async function getPlanResult<Mode extends PlanningMode>(
  mode: Mode,
  id: number,
  signal: AbortSignal,
) {
  return (
    await apiClient.get<PlanningResults[Mode]>(
      `/planning/${mode}-tasks/${id}/result`,
      { signal },
    )
  ).data;
}

export async function listPlans(request: TaskListRequest, signal: AbortSignal) {
  return (
    await apiClient.post<TaskList>('/planning/tasks/list', request, { signal })
  ).data;
}

export async function updateFavorite({
  mode,
  id,
  favorite,
}: {
  mode: PlanningMode;
  id: number;
  favorite: boolean;
}) {
  await apiClient.patch(`/planning/tasks/${mode}/${id}/favorite`, {
    is_favorite: favorite,
  });
}

export async function deletePlan({
  mode,
  id,
}: {
  mode: PlanningMode;
  id: number;
}) {
  await apiClient.delete(`/planning/${mode}-tasks`, {
    params: { taskIds: id },
  });
}

export async function getPlanningStats(signal: AbortSignal) {
  return (await apiClient.get<PlanningStats>('/planning/stats', { signal }))
    .data;
}
