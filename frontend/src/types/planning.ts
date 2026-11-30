import type {
  PlanningStatus,
  RoutePreference,
  TransportMode,
} from '@/constants/planning';

export type PlanningMode = 'single' | 'route' | 'multi' | 'smart';

export interface PlanningPreferences {
  preferred_transport_modes: string[] | null;
  accommodation_level: number[] | null;
  activity_preferences: string[] | null;
  attraction_categories: string[] | null;
  travel_style: string | null;
  budget_min: number | null;
  budget_max: number | null;
  budget_flexibility: string | null;
  dietary_restrictions: string | null;
  group_travel_preference: string | null;
  custom_preferences: string | null;
}

interface TripRequest extends Partial<PlanningPreferences> {
  source: string;
  departure_date: string;
  return_date: string;
  title?: string;
  group_size?: number;
  transport_mode?: TransportMode;
}

interface SingleRequest extends TripRequest {
  target: string;
}

interface RouteRequest extends SingleRequest {
  max_stopovers?: number;
  max_stopover_duration?: number;
  route_preference?: RoutePreference;
  max_detour_distance?: number;
  preferred_stop_types?: string[];
}

export interface NodeSchedule {
  location: string;
  arrival_date: string;
  departure_date: string;
}

interface MultiRequest extends TripRequest {
  nodes_schedule: NodeSchedule[];
}

interface SmartRequest extends TripRequest {
  max_travel_distance?: number;
  preferred_environment?: string;
  avoid_regions?: string[];
}

export interface PlanningRequests {
  single: SingleRequest;
  route: RouteRequest;
  multi: MultiRequest;
  smart: SmartRequest;
}

export type PlanningSubmission = {
  [Mode in PlanningMode]: { mode: Mode; request: PlanningRequests[Mode] };
}[PlanningMode];

export interface RouteLeg {
  from_location: string;
  from_time: string;
  to_location: string;
  to_time: string;
  transport_type: string;
  description: string;
  total_distance: number;
  estimated_time: string;
  cost: number | null;
  data_source: string;
  evidence_ids: string[];
}

export interface Accommodation {
  name: string;
  type: string;
  price_range: string;
  description: string;
  source_url: string | null;
}

export interface Activity {
  time: string;
  name: string;
  description: string;
  location: string;
  source_url: string;
}

export interface Highlight {
  name: string;
  description: string;
  best_visit_time: string;
  source_url: string;
}

export interface DayPlan {
  date: string;
  accommodation: Accommodation;
  activities: Activity[];
  route_plan: RouteLeg[];
  notes: string;
}

interface Waypoint {
  name: string;
  description: string;
  estimated_visit_time: string;
  visit_minutes: number;
  latitude: number;
  longitude: number;
  notes: string;
  source_url: string;
}

export interface BudgetBreakdown {
  transport: number | null;
  accommodation: number | null;
  meals_and_local_transport: number | null;
  activities: number | null;
}

export interface Evidence {
  id: string;
  provider: string;
  title: string;
  url: string;
}

export interface PlanResult {
  id: number;
  plan_title: string;
  plan_description: string;
  total_days: number;
  estimated_budget: number | null;
  is_favorite: boolean;
  currency: 'CNY';
  budget_breakdown: BudgetBreakdown;
  planning_notes: string[];
  data_sources: string[];
  evidence: Evidence[];
  daily_plan: DayPlan[];
}

export interface PlanningResults {
  single: PlanResult & { highlights: Highlight[]; tips: string[] };
  route: PlanResult & {
    route_plan: RouteLeg[];
    waypoints: Waypoint[];
    estimated_detour_distance: number;
  };
  multi: PlanResult & {
    nodes_details: { location: string; daily_plan: DayPlan[] }[];
    route_plan: RouteLeg[];
    highlights: Highlight[];
  };
  smart: PlanResult & {
    destination: string;
    travel_distance_km: number;
    recommendation_reasons: string[];
    destination_highlights: Highlight[];
  };
}

export interface TaskStatus {
  task_id: number;
  task_type: PlanningMode;
  status: PlanningStatus;
  has_result: boolean;
  title: string;
  created_at: string;
  error_code: string | null;
  error: string | null;
}

export interface TaskItem {
  id: number;
  planning_type: PlanningMode;
  status: PlanningStatus;
  title: string;
  source: string;
  target: string;
  departure_date: string;
  return_date: string;
  group_size: number;
  transport_mode: TransportMode;
  created_at: string;
  is_favorite: boolean;
}

type TaskFilter = Partial<
  Pick<
    TaskItem,
    | 'title'
    | 'source'
    | 'target'
    | 'planning_type'
    | 'status'
    | 'departure_date'
    | 'return_date'
    | 'group_size'
    | 'transport_mode'
    | 'created_at'
    | 'is_favorite'
  >
>;

type SortField = keyof TaskFilter | 'id';

export interface TaskListRequest {
  page?: number;
  size?: number;
  query?: TaskFilter;
  sort?: (SortField | `-${SortField}`)[];
}

export interface TaskList {
  total: number;
  data: TaskItem[];
}

export interface PlanningStats {
  total_plans: number;
  favorited_plans: number;
  mode_distribution: Record<PlanningMode, number>;
}
