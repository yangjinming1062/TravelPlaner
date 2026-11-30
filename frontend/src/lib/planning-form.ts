import {
  GROUP_TRAVEL_PREFERENCES,
  preferredTransport,
} from '@/constants/planning';
import type { RoutePreference, TransportMode } from '@/constants/planning';
import type {
  NodeSchedule,
  PlanningMode,
  PlanningPreferences,
  PlanningSubmission,
} from '@/types/planning';

type BudgetField = 'budget_min' | 'budget_max';
export type PreferenceEdits = Partial<
  Omit<PlanningPreferences, BudgetField> & Record<BudgetField, string>
>;

export function hasIncompleteInput(form: HTMLFormElement) {
  return Array.from(form.elements).some(
    (element) =>
      element instanceof HTMLInputElement &&
      element.willValidate &&
      element.validity.badInput,
  );
}

export function readInteger(
  value: string,
  label: string,
  min: number,
  max: number,
) {
  if (!value.trim()) return undefined;
  const number = Number(value);
  if (
    !/^\d+$/.test(value.trim()) ||
    !Number.isInteger(number) ||
    number < min ||
    number > max
  ) {
    throw new Error(
      `${label}须为 ${min.toLocaleString('zh-CN')} 至 ${max.toLocaleString('zh-CN')} 的整数。`,
    );
  }
  return number;
}

export function preferenceFields(saved?: PlanningPreferences): PreferenceEdits {
  return {
    ...saved,
    budget_min: saved?.budget_min?.toString() ?? '',
    budget_max: saved?.budget_max?.toString() ?? '',
  };
}

export function preferencePayload(
  edits: PreferenceEdits,
  effective: PreferenceEdits,
) {
  const min = readInteger(
    effective.budget_min ?? '',
    '最低预算',
    0,
    10_000_000,
  );
  const max = readInteger(
    effective.budget_max ?? '',
    '最高预算',
    0,
    10_000_000,
  );
  if (min !== undefined && max !== undefined && min > max)
    throw new Error('最低预算不能高于最高预算。');

  const { budget_min, budget_max, ...preferences } = edits;
  const payload: Partial<PlanningPreferences> = preferences;
  if (budget_min !== undefined) payload.budget_min = min ?? null;
  if (budget_max !== undefined) payload.budget_max = max ?? null;
  for (const field of [
    'travel_style',
    'budget_flexibility',
    'group_travel_preference',
    'dietary_restrictions',
    'custom_preferences',
  ] as const) {
    if (field in preferences)
      payload[field] = preferences[field]?.trim() || null;
  }
  return payload;
}

export const blankNode = (): NodeSchedule => ({
  location: '',
  arrival_date: '',
  departure_date: '',
});

export interface TripDraft {
  source: string;
  target: string;
  departure: string;
  returnDate: string;
  title: string;
  groupSize: string;
  transport: TransportMode | 'account';
  preferences: PreferenceEdits;
  route: {
    maxStopovers: string;
    maxStopoverDuration: string;
    preference: RoutePreference;
    maxDetourDistance: string;
    stopTypes: string[];
  };
  nodes: NodeSchedule[];
  smart: {
    maxDistance: string;
    environment: string;
    avoidRegions: string[];
    extraRegions: string;
  };
}

export function blankTrip(): TripDraft {
  return {
    source: '',
    target: '',
    departure: '',
    returnDate: '',
    title: '',
    groupSize: '',
    transport: 'account',
    preferences: {},
    route: {
      maxStopovers: '3',
      maxStopoverDuration: '2',
      preference: '平衡',
      maxDetourDistance: '100',
      stopTypes: [],
    },
    nodes: [blankNode()],
    smart: {
      maxDistance: '1000',
      environment: '',
      avoidRegions: [],
      extraRegions: '',
    },
  };
}

export const tripDraftKey = (mode: PlanningMode, id: number) => [
  'planning-draft',
  mode,
  id,
];

export function parseTaskId(value?: string | null) {
  if (!value || !/^\d+$/.test(value)) return null;
  const id = Number(value);
  return Number.isInteger(id) && id > 0 && id <= 2_147_483_647 ? id : null;
}

const DAY_MS = 86_400_000;

function calendarTime(date: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(date) || date.startsWith('0000')) return NaN;
  const time = Date.parse(`${date}T00:00:00Z`);
  return Number.isFinite(time) &&
    new Date(time).toISOString().slice(0, 10) === date
    ? time
    : NaN;
}

export function tripDays(departure: string, returnDate: string) {
  return (calendarTime(returnDate) - calendarTime(departure)) / DAY_MS + 1;
}

export function lastReturnDate(departure: string) {
  const time = calendarTime(departure);
  return Number.isFinite(time)
    ? new Date(Math.min(time + 29 * DAY_MS, Date.UTC(9999, 11, 31)))
        .toISOString()
        .slice(0, 10)
    : undefined;
}

export function suggestedGroupSize(preferences: PreferenceEdits) {
  return GROUP_TRAVEL_PREFERENCES.find(
    ({ value }) => value === preferences.group_travel_preference,
  )?.defaultGroupSize;
}

function name(value: string, label: string) {
  const trimmed = value.trim();
  if (!trimmed || [...trimmed].length > 128)
    throw new Error(`请填写${label}，最多 128 个字符。`);
  return trimmed;
}

export function tripSubmission(
  mode: PlanningMode,
  draft: TripDraft,
  saved?: PlanningPreferences,
): PlanningSubmission {
  const source = name(draft.source, '出发地');
  const days = tripDays(draft.departure, draft.returnDate);
  if (!Number.isFinite(days) || days < 1 || days > 30) {
    throw new Error('请填写有效的旅行日期。返程可与出发同日，行程最长 30 天。');
  }

  const effective = { ...preferenceFields(saved), ...draft.preferences };
  const transport = draft.transport === 'account' ? undefined : draft.transport;
  const effectiveTransport =
    transport ?? preferredTransport(effective.preferred_transport_modes);
  if (!effectiveTransport && saved) {
    throw new Error('请选择主要交通方式，或在旅行偏好中设置偏好交通方式。');
  }

  const common = {
    ...preferencePayload(draft.preferences, effective),
    title: draft.title.trim() || undefined,
    source,
    departure_date: draft.departure,
    return_date: draft.returnDate,
    group_size:
      readInteger(draft.groupSize, '出行人数', 1, 100) ??
      suggestedGroupSize(effective),
    transport_mode: transport,
  };

  switch (mode) {
    case 'single':
      return {
        mode,
        request: { ...common, target: name(draft.target, '目的地') },
      };
    case 'route': {
      const target = name(draft.target, '目的地');
      if (source.toLowerCase() === target.toLowerCase())
        throw new Error('沿途游玩的出发地和目的地须不同。');
      if (effectiveTransport === '飞机')
        return { mode, request: { ...common, target } };
      return {
        mode,
        request: {
          ...common,
          target,
          max_stopovers: readInteger(
            draft.route.maxStopovers,
            '最多停留点',
            0,
            10,
          ),
          max_stopover_duration: readInteger(
            draft.route.maxStopoverDuration,
            '单点停留上限',
            0,
            24,
          ),
          max_detour_distance: readInteger(
            draft.route.maxDetourDistance,
            '去程绕行上限',
            0,
            1500,
          ),
          route_preference: draft.route.preference,
          preferred_stop_types: draft.route.stopTypes,
        },
      };
    }
    case 'multi': {
      if (draft.nodes.length < 1 || draft.nodes.length > 16)
        throw new Error('请填写 1 至 16 个到访节点。');
      let previous = draft.departure;
      const nodes = draft.nodes.map((node, index) => {
        const location = name(node.location, `第 ${index + 1} 站的目的地`);
        const { arrival_date, departure_date } = node;
        if (
          !Number.isFinite(calendarTime(arrival_date)) ||
          !Number.isFinite(calendarTime(departure_date)) ||
          arrival_date < previous ||
          departure_date < arrival_date ||
          departure_date > draft.returnDate
        ) {
          throw new Error(
            `请检查第 ${index + 1} 站的日期。各站须按顺序且在旅行日期内，相邻站可同日交接。`,
          );
        }
        previous = departure_date;
        return { location, arrival_date, departure_date };
      });
      return { mode, request: { ...common, nodes_schedule: nodes } };
    }
    case 'smart': {
      const extra = draft.smart.extraRegions
        .split(/[,，、;；\n]/)
        .map((region) => region.trim())
        .filter(Boolean);
      const avoidRegions = [
        ...new Set([...draft.smart.avoidRegions, ...extra]),
      ];
      if (
        avoidRegions.length > 24 ||
        avoidRegions.some((region) => [...region].length > 160)
      ) {
        throw new Error('最多填写 24 个回避条件，每项最多 160 个字符。');
      }
      return {
        mode,
        request: {
          ...common,
          max_travel_distance: readInteger(
            draft.smart.maxDistance,
            '单程距离上限',
            0,
            10_000,
          ),
          preferred_environment: draft.smart.environment.trim(),
          avoid_regions: avoidRegions,
        },
      };
    }
  }
}
