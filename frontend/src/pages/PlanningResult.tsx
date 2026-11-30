import { useEffect } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  Clock3,
  Heart,
  LoaderCircle,
  MapPin,
  Printer,
  Wallet,
} from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { ApiError } from '@/api';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { DailyPlanList } from '@/components/shared/DailyPlan';
import { HighlightsList } from '@/components/shared/Highlights';
import {
  ItineraryReferences,
  PlaceLink,
} from '@/components/shared/ItineraryReferences';
import { BudgetCard, PlanNotes } from '@/components/shared/PlanSummary';
import { ErrorNotice, Loading } from '@/components/shared/RequestFeedback';
import { PLANNING_MODES } from '@/constants/planning';
import {
  usePlanResult,
  useTaskStatus,
  useUpdateFavorite,
} from '@/hooks/use-api';
import { formatCalendarDate, formatDistance, formatMoney } from '@/lib/format';
import { parseTaskId, tripDraftKey } from '@/lib/planning-form';
import type { PlanningMode, PlanningResults } from '@/types/planning';

type Itinerary = PlanningResults[PlanningMode];

function ModeOverview({ plan }: { plan: Itinerary }) {
  if ('destination' in plan) {
    return (
      <section
        className="rounded-xl border bg-card p-5 sm:p-6 print:break-inside-avoid"
        aria-labelledby="recommendation-heading"
      >
        <h2 id="recommendation-heading" className="text-lg font-semibold">
          推荐目的地
        </h2>
        <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="inline-flex items-center gap-1.5 text-xl font-semibold">
            <MapPin className="size-5 text-primary" aria-hidden />{' '}
            {plan.destination}
          </span>
          <span className="text-sm text-muted-foreground">
            单程 {formatDistance(plan.travel_distance_km)}
          </span>
        </p>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm leading-relaxed text-muted-foreground">
          {plan.recommendation_reasons.map((reason, index) => (
            <li key={index}>{reason}</li>
          ))}
        </ul>
      </section>
    );
  }

  if (!('route_plan' in plan)) return null;
  const stops =
    plan.route_plan.length > 0
      ? [
          plan.route_plan[0].from_location,
          ...plan.route_plan.map((route) => route.to_location),
        ]
      : [];

  return (
    <section
      className="space-y-4 rounded-xl border bg-card p-5 sm:p-6 print:break-inside-avoid"
      aria-labelledby="route-heading"
    >
      <h2 id="route-heading" className="text-lg font-semibold">
        全程路线
      </h2>
      {stops.length > 0 && (
        <ol className="flex flex-wrap items-center gap-2 text-sm">
          {stops.map((stop, index) => (
            <li
              key={index}
              className="inline-flex max-w-full items-center gap-2"
            >
              {index > 0 && (
                <ArrowRight
                  className="size-3.5 shrink-0 text-muted-foreground"
                  aria-hidden
                />
              )}
              <span className="break-words rounded-md bg-muted px-2.5 py-1.5 font-medium">
                {stop}
              </span>
            </li>
          ))}
        </ol>
      )}
      {'waypoints' in plan && (
        <p className="text-sm text-muted-foreground">
          去程绕行 {formatDistance(plan.estimated_detour_distance)} ·{' '}
          {plan.waypoints.length} 个经停点
        </p>
      )}
      {'nodes_details' in plan && plan.nodes_details.length > 0 && (
        <div className="border-t pt-4">
          <h3 className="text-sm font-semibold">各站日程</h3>
          <ol className="mt-2 divide-y">
            {plan.nodes_details.map((node, index) => (
              <li key={index} className="space-y-2 py-3 first:pt-0 last:pb-0">
                <h4 className="text-sm font-medium">{node.location}</h4>
                <ul className="space-y-1 text-sm text-muted-foreground">
                  {node.daily_plan.map((day) => (
                    <li key={day.date}>
                      <a
                        href={`#day-${day.date}`}
                        className="font-medium text-primary hover:underline"
                      >
                        {formatCalendarDate(day.date)}
                      </a>
                      {day.activities.length > 0 &&
                        ` · ${day.activities.map((activity) => activity.name).join('、')}`}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}

function Waypoints({ plan }: { plan: PlanningResults['route'] }) {
  if (!plan.waypoints.length) return null;
  return (
    <section
      className="rounded-xl border bg-card p-5 sm:p-6 print:mb-5"
      aria-labelledby="waypoints-heading"
    >
      <h2 id="waypoints-heading" className="text-lg font-semibold">
        沿途经停
      </h2>
      <ol className="mt-3 divide-y">
        {plan.waypoints.map((waypoint, index) => (
          <li
            key={index}
            className="space-y-1.5 py-3 first:pt-0 last:pb-0 print:break-inside-avoid"
          >
            <h3 className="font-semibold">{waypoint.name}</h3>
            <p className="text-sm text-muted-foreground">
              停留 {waypoint.visit_minutes} 分钟
            </p>
            {waypoint.description && (
              <p className="text-sm leading-relaxed text-muted-foreground">
                {waypoint.description}
              </p>
            )}
            {waypoint.notes && (
              <p className="text-sm leading-relaxed text-muted-foreground">
                {waypoint.notes}
              </p>
            )}
            <PlaceLink url={waypoint.source_url} />
          </li>
        ))}
      </ol>
    </section>
  );
}

function ItineraryView({
  mode,
  plan,
  editPath,
  canEdit,
}: {
  mode: PlanningMode;
  plan: Itinerary;
  editPath: string;
  canEdit: boolean;
}) {
  const favorite = useUpdateFavorite();

  useEffect(() => {
    const previous = document.title;
    document.title = `${plan.plan_title} · 旅行规划`;
    return () => {
      document.title = previous;
    };
  }, [plan.plan_title]);

  const highlights =
    'highlights' in plan
      ? plan.highlights
      : 'destination_highlights' in plan
        ? plan.destination_highlights
        : [];
  const firstDay = plan.daily_plan[0]?.date;
  const lastDay = plan.daily_plan.at(-1)?.date;

  return (
    <>
      <header className="rounded-xl border bg-[#133b3c] px-5 py-6 text-white sm:px-8 sm:py-8 print:border-0 print:bg-white print:p-0 print:text-black">
        <Badge
          variant="outline"
          className="border-white/30 text-white print:border-current print:text-black"
        >
          {PLANNING_MODES[mode].title}
        </Badge>
        <h1 className="mt-3 break-words text-3xl font-bold leading-tight sm:text-4xl">
          {plan.plan_title}
        </h1>
        <p className="mt-3 max-w-3xl whitespace-pre-line text-sm leading-relaxed text-white/90 sm:text-base print:text-black">
          {plan.plan_description}
        </p>
        <p className="mt-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-white/90 print:text-black">
          <span className="inline-flex items-center gap-2">
            <CalendarDays className="size-4" aria-hidden />
            {plan.total_days} 天
          </span>
          {firstDay && (
            <span>
              {formatCalendarDate(firstDay)}
              {lastDay &&
                lastDay !== firstDay &&
                `至${formatCalendarDate(lastDay)}`}
            </span>
          )}
          <a
            href="#budget-heading"
            className="inline-flex items-center gap-2 underline decoration-white/40 underline-offset-4 hover:decoration-current print:no-underline"
          >
            <Wallet className="size-4" aria-hidden />
            <span className="sr-only">参考费用</span>
            {formatMoney(plan.estimated_budget, plan.currency)}
          </a>
        </p>
      </header>

      <div className="my-5 flex flex-wrap items-center gap-2 print:hidden">
        <Button
          type="button"
          variant={plan.is_favorite ? 'secondary' : 'outline'}
          aria-pressed={plan.is_favorite}
          disabled={favorite.isPending}
          onClick={() =>
            favorite.mutate({ mode, id: plan.id, favorite: !plan.is_favorite })
          }
        >
          <Heart
            className={`mr-2 size-4 ${plan.is_favorite ? 'fill-current text-red-700' : ''}`}
            aria-hidden
          />
          {plan.is_favorite ? '已收藏' : '收藏行程'}
        </Button>
        <Button type="button" variant="outline" onClick={() => window.print()}>
          <Printer className="mr-2 size-4" aria-hidden /> 打印 / 保存 PDF
        </Button>
        <Button asChild variant="outline">
          <Link to={editPath}>
            {canEdit ? '调整条件并重新规划' : '新建规划'}
          </Link>
        </Button>
      </div>
      {favorite.isError && (
        <div className="mb-5 print:hidden">
          <ErrorNotice>{favorite.error.message}</ErrorNotice>
        </div>
      )}
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_19rem] print:mt-5 print:block">
        <div className="space-y-5">
          <ModeOverview plan={plan} />
          <DailyPlanList plan={plan} />
          <ItineraryReferences
            evidence={plan.evidence}
            sources={plan.data_sources}
          />
        </div>
        <aside aria-label="行程费用与提示" className="space-y-5 print:mt-5">
          <BudgetCard plan={plan} />
          {'waypoints' in plan && <Waypoints plan={plan} />}
          <HighlightsList highlights={highlights} />
          <PlanNotes title="规划说明" notes={plan.planning_notes} />
          {'tips' in plan && <PlanNotes title="出行提示" notes={plan.tips} />}
        </aside>
      </div>
    </>
  );
}

function TaskResult({ mode, id }: { mode: PlanningMode; id: number }) {
  const client = useQueryClient();
  const status = useTaskStatus(mode, id);
  const task = status.data;
  const result = usePlanResult(
    mode,
    id,
    task?.status === 'completed' && task.has_result,
  );
  const canEdit = Boolean(client.getQueryData(tripDraftKey(mode, id)));
  const editPath = `/${mode}/task${canEdit ? `?from=${id}` : ''}`;
  const statusMissing =
    status.error instanceof ApiError && status.error.status === 404;
  const resultMissing =
    result.error instanceof ApiError && result.error.status === 404;

  if (statusMissing || resultMissing) {
    return (
      <ErrorNotice>规划任务不存在，可能已被删除，或已切换账号。</ErrorNotice>
    );
  }
  if (!task) {
    if (status.isError)
      return (
        <ErrorNotice
          onRetry={() => void status.refetch()}
          busy={status.isFetching}
        >
          {status.error.message}
        </ErrorNotice>
      );
    return <Loading>正在读取任务状态…</Loading>;
  }
  if (task.status === 'failed') {
    return (
      <section className="space-y-4 rounded-xl border bg-card p-5 sm:p-8">
        <h1 className="break-words text-2xl font-bold">{task.title}</h1>
        <ErrorNotice>
          <p className="font-medium">行程生成失败</p>
          <p className="mt-1">
            {task.error || '暂时无法生成行程，请调整条件后重新提交。'}
          </p>
          {task.error_code && (
            <p className="mt-1 text-xs">错误代码 {task.error_code}</p>
          )}
        </ErrorNotice>
        <Button asChild>
          <Link to={editPath}>
            {canEdit ? '调整条件并重新规划' : '新建规划'}
          </Link>
        </Button>
      </section>
    );
  }
  if (task.status !== 'completed') {
    const queued = task.status === 'pending';
    const Icon = queued ? Clock3 : LoaderCircle;
    return (
      <section className="rounded-xl border bg-card px-5 py-10 text-center sm:px-8 sm:py-14">
        <Icon
          className={`mx-auto mb-4 size-8 text-primary ${queued ? '' : 'animate-spin motion-reduce:animate-none'}`}
          aria-hidden
        />
        <h1 className="break-words text-2xl font-bold">{task.title}</h1>
        <div role="status" className="mt-3">
          <p className="font-semibold text-primary">
            {queued ? '等待处理' : '正在生成行程'}
          </p>
          <p className="mt-2 text-sm text-muted-foreground">
            任务会在后台继续。你可以稍后从规划历史查看结果。
          </p>
        </div>
        {status.isError && (
          <div className="mx-auto mt-4 max-w-lg text-left">
            <ErrorNotice
              onRetry={() => void status.refetch()}
              busy={status.isFetching}
            >
              暂时无法更新任务状态。
            </ErrorNotice>
          </div>
        )}
      </section>
    );
  }
  if (!task.has_result) {
    return (
      <ErrorNotice
        onRetry={() => void status.refetch()}
        busy={status.isFetching}
      >
        暂时无法读取已完成的行程。
      </ErrorNotice>
    );
  }
  if (result.isError) {
    return (
      <ErrorNotice
        onRetry={() => void result.refetch()}
        busy={result.isFetching}
      >
        {result.error.message}
      </ErrorNotice>
    );
  }
  if (!result.data) return <Loading>正在读取行程…</Loading>;

  return (
    <ItineraryView
      mode={mode}
      plan={result.data}
      editPath={editPath}
      canEdit={canEdit}
    />
  );
}

export default function PlanningResult({ mode }: { mode: PlanningMode }) {
  const { taskId } = useParams();
  const id = parseTaskId(taskId);

  return (
    <main className="mx-auto max-w-6xl px-4 py-6 sm:px-8 sm:py-8 print:max-w-none print:p-0">
      <Link
        to={`/planning-history?type=${mode}`}
        className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline print:hidden"
      >
        <ArrowLeft className="size-4" aria-hidden /> 规划历史
      </Link>
      {id === null ? (
        <ErrorNotice>规划任务编号无效。</ErrorNotice>
      ) : (
        <TaskResult key={`${mode}-${id}`} mode={mode} id={id} />
      )}
    </main>
  );
}
