import { useRef, useState, type FormEvent } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  ChevronDown,
  LoaderCircle,
  Plus,
  Send,
  Trash2,
} from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Textarea } from '@/components/ui/textarea';
import PreferencesSection, {
  ChoiceField,
} from '@/components/shared/PreferencesSection';
import { ErrorNotice, Loading } from '@/components/shared/RequestFeedback';
import {
  AVOID_REGIONS,
  ENVIRONMENT_PREFERENCES,
  PLANNING_MODES,
  PREFERRED_STOP_TYPES,
  ROUTE_PREFERENCES,
  TRANSPORT_MODES,
  preferredTransport,
  type RoutePreference,
  type TransportMode,
} from '@/constants/planning';
import { useCreatePlan, useUserPreferences } from '@/hooks/use-api';
import {
  blankNode,
  blankTrip,
  hasIncompleteInput,
  lastReturnDate,
  parseTaskId,
  preferenceFields,
  suggestedGroupSize,
  tripDays,
  tripDraftKey,
  tripSubmission,
  type TripDraft,
} from '@/lib/planning-form';
import type { NodeSchedule, PlanningMode } from '@/types/planning';

const sectionClass = 'space-y-5 rounded-xl border bg-card p-5 sm:p-6';

function RouteFields({
  value,
  onChange,
  plane,
  disabled,
}: {
  value: TripDraft['route'];
  onChange: (values: Partial<TripDraft['route']>) => void;
  plane: boolean;
  disabled: boolean;
}) {
  return (
    <section className={sectionClass} aria-labelledby="route-fields">
      <div>
        <h2 id="route-fields" className="text-lg font-semibold">
          沿途停留
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          {plane
            ? '飞机行程仅安排起终点。'
            : '绕行上限按去程相对直达路线增加的总距离计算。'}
        </p>
      </div>
      <fieldset
        disabled={disabled || plane}
        className="space-y-5 disabled:opacity-60"
      >
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="max-stopovers">最多停留点</Label>
            <Input
              id="max-stopovers"
              type="number"
              min={0}
              max={10}
              placeholder="3"
              value={value.maxStopovers}
              onChange={(event) =>
                onChange({ maxStopovers: event.target.value })
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="max-stopover-duration">单点停留上限（小时）</Label>
            <Input
              id="max-stopover-duration"
              type="number"
              min={0}
              max={24}
              placeholder="2"
              value={value.maxStopoverDuration}
              onChange={(event) =>
                onChange({ maxStopoverDuration: event.target.value })
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="max-detour">去程绕行上限（公里）</Label>
            <Input
              id="max-detour"
              type="number"
              min={0}
              max={1500}
              placeholder="100"
              value={value.maxDetourDistance}
              onChange={(event) =>
                onChange({ maxDetourDistance: event.target.value })
              }
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="route-preference">路线偏好</Label>
            <Select
              value={value.preference}
              disabled={disabled || plane}
              onValueChange={(option: RoutePreference) =>
                onChange({ preference: option })
              }
            >
              <SelectTrigger id="route-preference">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {ROUTE_PREFERENCES.map(({ value, label }) => (
                  <SelectItem key={value} value={value}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        </div>
        <ChoiceField
          label="偏好停留类型"
          options={PREFERRED_STOP_TYPES}
          value={value.stopTypes}
          onChange={(stopTypes) => onChange({ stopTypes })}
          disabled={disabled || plane}
        />
      </fieldset>
    </section>
  );
}

function MultiFields({
  nodes,
  onChange,
  departure,
  returnDate,
}: {
  nodes: NodeSchedule[];
  onChange: (nodes: NodeSchedule[]) => void;
  departure: string;
  returnDate: string;
}) {
  function updateNode(index: number, patch: Partial<NodeSchedule>) {
    onChange(
      nodes.map((node, i) => (i === index ? { ...node, ...patch } : node)),
    );
  }

  return (
    <section className={sectionClass} aria-labelledby="multi-fields">
      <div>
        <h2 id="multi-fields" className="text-lg font-semibold">
          到访节点
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          按到访顺序填写。各站日期须在旅行日期内，相邻站可以同日交接。
        </p>
      </div>
      {nodes.map((node, index) => (
        <fieldset
          key={index}
          className="space-y-4 rounded-lg border bg-muted/30 p-4"
        >
          <legend className="px-2 text-sm font-semibold">
            第 {index + 1} 站
          </legend>
          <div className="flex items-end gap-2">
            <div className="min-w-0 flex-1 space-y-2">
              <Label htmlFor={`node-${index}`}>目的地</Label>
              <Input
                id={`node-${index}`}
                required
                maxLength={128}
                placeholder="例如 杭州市"
                value={node.location}
                onChange={(event) =>
                  updateNode(index, { location: event.target.value })
                }
              />
            </div>
            {nodes.length > 1 && (
              <Button
                type="button"
                variant="ghost"
                size="icon"
                onClick={() => onChange(nodes.filter((_, i) => i !== index))}
                aria-label={`移除第 ${index + 1} 站`}
              >
                <Trash2 className="size-4" aria-hidden />
              </Button>
            )}
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="min-w-0 space-y-2">
              <Label htmlFor={`node-arrival-${index}`}>抵达日期</Label>
              <Input
                className="min-w-0"
                id={`node-arrival-${index}`}
                type="date"
                required
                min={nodes[index - 1]?.departure_date || departure || undefined}
                max={returnDate || undefined}
                value={node.arrival_date}
                onChange={(event) =>
                  updateNode(index, { arrival_date: event.target.value })
                }
              />
            </div>
            <div className="min-w-0 space-y-2">
              <Label htmlFor={`node-departure-${index}`}>离开日期</Label>
              <Input
                className="min-w-0"
                id={`node-departure-${index}`}
                type="date"
                required
                min={node.arrival_date || departure || undefined}
                max={returnDate || undefined}
                value={node.departure_date}
                onChange={(event) =>
                  updateNode(index, { departure_date: event.target.value })
                }
              />
            </div>
          </div>
        </fieldset>
      ))}
      <Button
        type="button"
        variant="outline"
        disabled={nodes.length >= 16}
        onClick={() => onChange([...nodes, blankNode()])}
      >
        <Plus className="mr-2 size-4" aria-hidden /> 添加目的地
      </Button>
    </section>
  );
}

function SmartFields({
  value,
  onChange,
  disabled,
}: {
  value: TripDraft['smart'];
  onChange: (values: Partial<TripDraft['smart']>) => void;
  disabled: boolean;
}) {
  return (
    <section className={sectionClass} aria-labelledby="smart-fields">
      <h2 id="smart-fields" className="text-lg font-semibold">
        推荐条件
      </h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-2">
          <Label htmlFor="max-distance">单程距离上限（公里）</Label>
          <Input
            id="max-distance"
            type="number"
            min={0}
            max={10_000}
            value={value.maxDistance}
            placeholder="1000"
            onChange={(event) => onChange({ maxDistance: event.target.value })}
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="environment">环境偏好</Label>
          <Input
            id="environment"
            list="environment-options"
            maxLength={128}
            value={value.environment}
            placeholder="例如海滨度假，也可自行填写"
            onChange={(event) => onChange({ environment: event.target.value })}
          />
          <datalist id="environment-options">
            {ENVIRONMENT_PREFERENCES.map(({ value }) => (
              <option key={value} value={value} />
            ))}
          </datalist>
        </div>
      </div>
      <ChoiceField
        label="常见回避条件"
        options={AVOID_REGIONS}
        value={value.avoidRegions}
        onChange={(avoidRegions) => onChange({ avoidRegions })}
        disabled={disabled}
      />
      <div className="space-y-2">
        <Label htmlFor="avoid-regions">其他回避地区或条件</Label>
        <Textarea
          id="avoid-regions"
          rows={2}
          value={value.extraRegions}
          onChange={(event) => onChange({ extraRegions: event.target.value })}
          placeholder="可填写地区名称，使用逗号或换行分隔"
        />
      </div>
    </section>
  );
}

export default function PlanningTask({ mode }: { mode: PlanningMode }) {
  const navigate = useNavigate();
  const client = useQueryClient();
  const [params] = useSearchParams();
  const original = parseTaskId(params.get('from'));
  const [draft, setDraft] = useState(
    () =>
      (original &&
        client.getQueryData<TripDraft>(tripDraftKey(mode, original))) ||
      blankTrip(),
  );
  const [error, setError] = useState('');
  const submitting = useRef(false);
  const preferences = useUserPreferences();
  const { mutate, isPending } = useCreatePlan();
  const effective = {
    ...preferenceFields(preferences.data),
    ...draft.preferences,
  };
  const transportDefault = preferredTransport(
    effective.preferred_transport_modes,
  );
  const groupDefault = suggestedGroupSize(effective) ?? 1;
  const transport =
    draft.transport === 'account' ? transportDefault : draft.transport;
  const { title, description } = PLANNING_MODES[mode];
  const days = tripDays(draft.departure, draft.returnDate);

  function update(patch: Partial<TripDraft>) {
    setDraft((current) => ({ ...current, ...patch }));
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting.current || isPending) return;
    if (hasIncompleteInput(event.currentTarget)) {
      setError('请完成日期和数字的输入。');
      return;
    }
    setError('');

    try {
      const submission = tripSubmission(mode, draft, preferences.data);
      submitting.current = true;
      mutate(submission, {
        onSuccess(id) {
          client.setQueryData(tripDraftKey(mode, id), draft);
          navigate(`/${mode}/result/${id}`);
        },
        onError(error) {
          setError(error.message);
        },
        onSettled() {
          submitting.current = false;
        },
      });
    } catch (error) {
      setError(
        error instanceof Error ? error.message : '请检查填写的行程条件。',
      );
    }
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-7 sm:px-8 sm:py-10">
      <Link
        to="/#planning-modes"
        className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
      >
        <ArrowLeft className="size-4" aria-hidden /> 选择规划模式
      </Link>
      <div className="mb-6 mt-4">
        <h1 className="text-3xl font-bold sm:text-4xl">{title}规划</h1>
        <p className="mt-2 text-muted-foreground">{description}</p>
      </div>

      <form noValidate onSubmit={onSubmit}>
        <fieldset disabled={isPending} className="min-w-0 space-y-5">
          <section className={sectionClass} aria-labelledby="trip-fields">
            <h2 id="trip-fields" className="text-lg font-semibold">
              地点与日期
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="source">出发地</Label>
                <Input
                  id="source"
                  required
                  maxLength={128}
                  placeholder="例如 上海市"
                  value={draft.source}
                  onChange={(event) => update({ source: event.target.value })}
                />
              </div>
              {(mode === 'single' || mode === 'route') && (
                <div className="space-y-2">
                  <Label htmlFor="target">目的地</Label>
                  <Input
                    id="target"
                    required
                    maxLength={128}
                    placeholder="城市、景区或具体地点"
                    value={draft.target}
                    onChange={(event) => update({ target: event.target.value })}
                  />
                </div>
              )}
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="min-w-0 space-y-2">
                <Label htmlFor="departure">出发日期</Label>
                <Input
                  className="min-w-0"
                  id="departure"
                  type="date"
                  required
                  value={draft.departure}
                  onChange={(event) =>
                    update({ departure: event.target.value })
                  }
                />
              </div>
              <div className="min-w-0 space-y-2">
                <Label htmlFor="return">返程日期</Label>
                <Input
                  className="min-w-0"
                  id="return"
                  type="date"
                  required
                  min={draft.departure || undefined}
                  max={lastReturnDate(draft.departure)}
                  value={draft.returnDate}
                  onChange={(event) =>
                    update({ returnDate: event.target.value })
                  }
                  aria-describedby="trip-days"
                />
              </div>
            </div>
            <p id="trip-days" className="text-sm text-muted-foreground">
              {days >= 1 && days <= 30
                ? `行程共 ${days} 天`
                : '返程可与出发同日。行程最长 30 天。'}
            </p>
          </section>

          {mode === 'route' && (
            <RouteFields
              value={draft.route}
              onChange={(patch) =>
                update({ route: { ...draft.route, ...patch } })
              }
              plane={transport === '飞机'}
              disabled={isPending}
            />
          )}
          {mode === 'multi' && (
            <MultiFields
              nodes={draft.nodes}
              onChange={(nodes) => update({ nodes })}
              departure={draft.departure}
              returnDate={draft.returnDate}
            />
          )}
          {mode === 'smart' && (
            <SmartFields
              value={draft.smart}
              onChange={(patch) =>
                update({ smart: { ...draft.smart, ...patch } })
              }
              disabled={isPending}
            />
          )}

          <section className={sectionClass} aria-labelledby="trip-settings">
            <h2 id="trip-settings" className="text-lg font-semibold">
              出行设置
            </h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="transport">主要交通方式</Label>
                <Select
                  value={draft.transport}
                  onValueChange={(option: TripDraft['transport']) =>
                    update({ transport: option })
                  }
                  disabled={isPending}
                >
                  <SelectTrigger id="transport">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="account">
                      按偏好设置
                      {transportDefault ? `（${transportDefault}）` : ''}
                    </SelectItem>
                    {TRANSPORT_MODES.map(
                      ({
                        value,
                        label,
                      }: {
                        value: TransportMode;
                        label: string;
                      }) => (
                        <SelectItem key={value} value={value}>
                          {label}
                        </SelectItem>
                      ),
                    )}
                  </SelectContent>
                </Select>
                {!transportDefault &&
                  draft.transport === 'account' &&
                  !preferences.isPending && (
                    <p className="text-sm text-muted-foreground">
                      请选择主要交通方式，或在下方添加偏好交通方式。
                    </p>
                  )}
              </div>
              <div className="space-y-2">
                <Label htmlFor="group-size">出行人数</Label>
                <Input
                  id="group-size"
                  type="number"
                  inputMode="numeric"
                  min={1}
                  max={100}
                  placeholder={`默认 ${groupDefault} 人`}
                  value={draft.groupSize}
                  onChange={(event) =>
                    update({ groupSize: event.target.value })
                  }
                />
              </div>
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="trip-title">规划标题</Label>
                <Input
                  id="trip-title"
                  maxLength={128}
                  value={draft.title}
                  onChange={(event) => update({ title: event.target.value })}
                  placeholder="留空则自动生成"
                />
              </div>
            </div>
          </section>

          <details
            className="group rounded-xl border bg-card"
            open={Object.keys(draft.preferences).length > 0 || undefined}
          >
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 p-5 [&::-webkit-details-marker]:hidden sm:p-6">
              <span>
                <span className="block font-semibold">本次旅行偏好</span>
                <span className="mt-1 block text-sm text-muted-foreground">
                  沿用账户偏好，可单独调整本次行程。
                </span>
              </span>
              <ChevronDown
                className="size-5 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
                aria-hidden
              />
            </summary>
            <div className="space-y-5 border-t p-5 sm:p-6">
              {preferences.isError && (
                <ErrorNotice
                  onRetry={() => void preferences.refetch()}
                  busy={preferences.isFetching}
                >
                  暂时无法读取账户偏好。提交时仍会沿用已保存且未调整的设置。
                </ErrorNotice>
              )}
              {preferences.isPending ? (
                <Loading>正在读取账户偏好…</Loading>
              ) : (
                <PreferencesSection
                  value={effective}
                  onChange={(patch) =>
                    update({ preferences: { ...draft.preferences, ...patch } })
                  }
                  disabled={isPending}
                />
              )}
              {Object.keys(draft.preferences).length > 0 && (
                <Button
                  variant="outline"
                  type="button"
                  onClick={() => update({ preferences: {} })}
                >
                  恢复账户偏好
                </Button>
              )}
            </div>
          </details>

          {error && <ErrorNotice>{error}</ErrorNotice>}
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Button asChild variant="outline">
              <Link to={`/planning-history?type=${mode}`}>规划历史</Link>
            </Button>
            <Button
              type="submit"
              disabled={isPending}
              size="lg"
              className="min-w-36"
            >
              {isPending ? (
                <LoaderCircle
                  className="mr-2 size-4 animate-spin motion-reduce:animate-none"
                  aria-hidden
                />
              ) : (
                <Send className="mr-2 size-4" aria-hidden />
              )}
              {isPending ? '提交中…' : '生成行程'}
            </Button>
          </div>
        </fieldset>
      </form>
    </main>
  );
}
