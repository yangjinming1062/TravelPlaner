import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type MouseEvent,
} from 'react';
import {
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Heart,
  MapPin,
  Plus,
  Search,
  Trash2,
} from 'lucide-react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog';
import { Badge } from '@/components/ui/badge';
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
import { ErrorNotice, Loading } from '@/components/shared/RequestFeedback';
import {
  PLANNING_MODES,
  PLANNING_STATUS,
  isPlanningMode,
  planningModes,
  type PlanningStatus,
} from '@/constants/planning';
import {
  useDeletePlan,
  usePlanningHistory,
  useUpdateFavorite,
} from '@/hooks/use-api';
import { formatCalendarDate } from '@/lib/format';
import type { TaskItem, TaskListRequest } from '@/types/planning';

const PAGE_SIZE = 10;
const createdDate = new Intl.DateTimeFormat('zh-CN', {
  dateStyle: 'medium',
  timeStyle: 'short',
});
const searchFields = { title: '规划标题', source: '出发地', target: '目的地' };
type SearchField = keyof typeof searchFields;

const statusVariant = {
  completed: 'default',
  failed: 'destructive',
  pending: 'outline',
  processing: 'secondary',
} as const;
const taskAction: Record<PlanningStatus, string> = {
  completed: '查看行程',
  failed: '查看原因',
  pending: '查看进度',
  processing: '查看进度',
};

function HistorySearch({
  activeField,
  activeTerm,
  onSearch,
}: {
  activeField: SearchField;
  activeTerm: string;
  onSearch: (field: SearchField, term: string) => void;
}) {
  const [field, setField] = useState(activeField);
  const [term, setTerm] = useState(activeTerm);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSearch(field, term.trim());
  }

  return (
    <form
      onSubmit={submit}
      role="search"
      className="grid gap-3 sm:grid-cols-[10rem_minmax(0,1fr)_auto]"
    >
      <div>
        <Label htmlFor="search-field" className="sr-only">
          搜索范围
        </Label>
        <Select
          value={field}
          onValueChange={(option: SearchField) => setField(option)}
        >
          <SelectTrigger id="search-field">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {(Object.keys(searchFields) as SearchField[]).map((value) => (
              <SelectItem key={value} value={value}>
                {searchFields[value]}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <div>
        <Label htmlFor="history-search" className="sr-only">
          搜索规划
        </Label>
        <Input
          id="history-search"
          placeholder={`输入${searchFields[field]}`}
          maxLength={128}
          value={term}
          onChange={(event) => setTerm(event.target.value)}
        />
      </div>
      <Button type="submit">
        <Search className="mr-2 size-4" aria-hidden /> 搜索
      </Button>
    </form>
  );
}

function HistoryCard({
  task,
  saving,
  onFavorite,
  onDelete,
}: {
  task: TaskItem;
  saving: boolean;
  onFavorite: () => void;
  onDelete: (event: MouseEvent<HTMLButtonElement>) => void;
}) {
  return (
    <article className="flex flex-col gap-4 rounded-xl border bg-card p-5 transition-shadow hover:shadow-soft md:flex-row md:items-center md:justify-between">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">
            {PLANNING_MODES[task.planning_type].title}
          </Badge>
          <Badge variant={statusVariant[task.status]}>
            {PLANNING_STATUS.find(({ value }) => value === task.status)?.label}
          </Badge>
        </div>
        <h2 className="mt-2 break-words text-lg font-semibold">
          <Link
            to={`/${task.planning_type}/result/${task.id}`}
            className="hover:text-primary hover:underline"
          >
            {task.title}
          </Link>
        </h2>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted-foreground">
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="size-4 shrink-0" aria-hidden />
            <span className="break-words">
              {task.source} → {task.target || '由系统推荐'}
            </span>
          </span>
          <span className="inline-flex flex-wrap items-center gap-1.5">
            <CalendarDays className="size-4 shrink-0" aria-hidden />
            <time dateTime={task.departure_date}>
              {formatCalendarDate(task.departure_date)}
            </time>{' '}
            至
            <time dateTime={task.return_date}>
              {formatCalendarDate(task.return_date)}
            </time>
          </span>
          <span>
            {task.transport_mode} · {task.group_size} 人
          </span>
          <span>
            创建于{' '}
            <time dateTime={task.created_at}>
              {createdDate.format(new Date(task.created_at))}
            </time>
          </span>
        </div>
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {task.status === 'completed' && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            disabled={saving}
            onClick={onFavorite}
            aria-pressed={task.is_favorite}
            aria-label={task.is_favorite ? '取消收藏' : '收藏行程'}
          >
            <Heart
              className={`size-4 ${task.is_favorite ? 'fill-current text-red-700' : ''}`}
              aria-hidden
            />
          </Button>
        )}
        <Button
          type="button"
          variant="ghost"
          size="icon"
          onClick={onDelete}
          aria-label={`删除规划 ${task.title}`}
        >
          <Trash2 className="size-4" aria-hidden />
        </Button>
        <Button asChild size="sm" variant="outline">
          <Link to={`/${task.planning_type}/result/${task.id}`}>
            {taskAction[task.status]}
          </Link>
        </Button>
      </div>
    </article>
  );
}

export default function PlanningHistory() {
  const [params, setParams] = useSearchParams();
  const modeValue = params.get('type') ?? '';
  const mode = isPlanningMode(modeValue) ? modeValue : undefined;
  const status = PLANNING_STATUS.find(
    ({ value }) => value === params.get('status'),
  )?.value;
  const favoriteOnly = params.get('favorites') === '1';
  const term = (params.get('q') || '').trim().slice(0, 128);
  const fieldValue = params.get('field');
  const field: SearchField =
    fieldValue === 'source' || fieldValue === 'target' ? fieldValue : 'title';
  const number = Number(params.get('page'));
  const page =
    Number.isInteger(number) && number > 1 && number <= 1_000_001 ? number : 1;
  const oldest = params.get('sort') === 'asc';
  const request: TaskListRequest = {
    page: page - 1,
    size: PAGE_SIZE,
    sort: [oldest ? 'created_at' : '-created_at'],
    query: {
      planning_type: mode,
      status,
      is_favorite: favoriteOnly ? true : undefined,
      ...(term ? { [field]: term } : {}),
    },
  };

  const history = usePlanningHistory(request);
  const favorite = useUpdateFavorite();
  const remove = useDeletePlan();
  const [deleting, setDeleting] = useState<TaskItem | null>(null);
  const deleteTrigger = useRef<HTMLButtonElement | null>(null);
  const title = useRef<HTMLHeadingElement>(null);

  const total = history.data?.total ?? 0;
  const pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasFilters = Boolean(term || mode || status || favoriteOnly);

  useEffect(() => {
    if (!history.isSuccess || page <= pages) return;
    const next = new URLSearchParams(params);
    if (pages === 1) next.delete('page');
    else next.set('page', String(pages));
    setParams(next, { replace: true });
  }, [history.isSuccess, page, pages, params, setParams]);

  function setFilters(changes: Record<string, string | null>) {
    const next = new URLSearchParams(params);
    next.delete('page');
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    setParams(next);
  }

  return (
    <main className="mx-auto max-w-6xl space-y-5 px-4 py-7 sm:px-8 sm:py-10">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1
            ref={title}
            tabIndex={-1}
            className="text-3xl font-bold sm:text-4xl"
          >
            规划历史
          </h1>
          {history.isSuccess && (
            <p className="mt-2 text-sm text-muted-foreground">
              共 {total} 条规划
            </p>
          )}
        </div>
        <Button asChild>
          <Link to={mode ? `/${mode}/task` : '/#planning-modes'}>
            <Plus className="mr-2 size-4" aria-hidden /> 新建规划
          </Link>
        </Button>
      </header>

      <section
        aria-label="筛选规划记录"
        className="space-y-4 rounded-xl border bg-card p-5"
      >
        <HistorySearch
          key={`${field}:${term}`}
          activeField={field}
          activeTerm={term}
          onSearch={(searchField, value) =>
            setFilters({
              q: value,
              field: searchField === 'title' ? null : searchField,
            })
          }
        />
        <div className="grid grid-cols-2 gap-2 md:grid-cols-[repeat(3,10rem)_auto] md:gap-3">
          <Select
            value={mode ?? 'all'}
            onValueChange={(value) =>
              setFilters({ type: value === 'all' ? null : value })
            }
          >
            <SelectTrigger aria-label="规划类型">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部类型</SelectItem>
              {planningModes.map((mode) => (
                <SelectItem key={mode} value={mode}>
                  {PLANNING_MODES[mode].title}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select
            value={status ?? 'all'}
            onValueChange={(value) =>
              setFilters({ status: value === 'all' ? null : value })
            }
          >
            <SelectTrigger aria-label="任务状态">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">全部状态</SelectItem>
              {PLANNING_STATUS.map(({ value, label }) => (
                <SelectItem key={value} value={value}>
                  {label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Select
            value={oldest ? 'asc' : 'desc'}
            onValueChange={(value) =>
              setFilters({ sort: value === 'asc' ? value : null })
            }
          >
            <SelectTrigger aria-label="排序">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="desc">最新创建</SelectItem>
              <SelectItem value="asc">最早创建</SelectItem>
            </SelectContent>
          </Select>
          <Button
            type="button"
            variant={favoriteOnly ? 'secondary' : 'outline'}
            className="justify-start md:w-fit"
            aria-pressed={favoriteOnly}
            onClick={() => setFilters({ favorites: favoriteOnly ? null : '1' })}
          >
            <Heart
              className={`mr-2 size-4 ${favoriteOnly ? 'fill-current text-red-700' : ''}`}
              aria-hidden
            />{' '}
            仅收藏
          </Button>
        </div>
      </section>

      {history.isPending && <Loading>正在读取规划历史…</Loading>}
      {history.isError && (
        <ErrorNotice
          onRetry={() => void history.refetch()}
          busy={history.isFetching}
        >
          {history.error.message}
        </ErrorNotice>
      )}
      {favorite.isError && <ErrorNotice>{favorite.error.message}</ErrorNotice>}

      {history.data && (
        <>
          <div className="space-y-3">
            {history.data.data.map((task) => (
              <HistoryCard
                key={task.id}
                task={task}
                saving={favorite.isPending}
                onFavorite={() =>
                  favorite.mutate({
                    mode: task.planning_type,
                    id: task.id,
                    favorite: !task.is_favorite,
                  })
                }
                onDelete={(event) => {
                  deleteTrigger.current = event.currentTarget;
                  remove.reset();
                  setDeleting(task);
                }}
              />
            ))}
          </div>
          {total === 0 && !history.isError && (
            <section className="rounded-xl border bg-card px-4 py-10 text-center">
              <p className="font-semibold">
                {hasFilters ? '没有符合条件的规划' : '还没有旅行规划'}
              </p>
              <Button
                type="button"
                asChild={!hasFilters}
                variant="outline"
                className="mt-3"
                onClick={hasFilters ? () => setParams({}) : undefined}
              >
                {hasFilters ? (
                  '清除筛选'
                ) : (
                  <Link to="/#planning-modes">选择规划模式</Link>
                )}
              </Button>
            </section>
          )}
          {pages > 1 && (
            <nav
              aria-label="规划历史分页"
              className="flex flex-wrap items-center justify-center gap-3"
            >
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page <= 1}
                onClick={() => setFilters({ page: String(page - 1) })}
              >
                <ChevronLeft className="mr-1 size-4" aria-hidden /> 上一页
              </Button>
              <span className="text-sm text-muted-foreground">
                第 {page} / {pages} 页
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={page >= pages}
                onClick={() => setFilters({ page: String(page + 1) })}
              >
                下一页 <ChevronRight className="ml-1 size-4" aria-hidden />
              </Button>
            </nav>
          )}
        </>
      )}

      <AlertDialog
        open={deleting !== null}
        onOpenChange={(opened) => {
          if (!opened && !remove.isPending) setDeleting(null);
        }}
      >
        <AlertDialogContent
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            if (deleteTrigger.current?.isConnected)
              deleteTrigger.current.focus();
            else title.current?.focus();
          }}
        >
          <AlertDialogHeader>
            <AlertDialogTitle>删除这条规划？</AlertDialogTitle>
            <AlertDialogDescription className="break-words">
              「{deleting?.title}」及其行程将从规划历史中删除。
            </AlertDialogDescription>
          </AlertDialogHeader>
          {remove.isError && <ErrorNotice>{remove.error.message}</ErrorNotice>}
          <AlertDialogFooter>
            <AlertDialogCancel disabled={remove.isPending}>
              取消
            </AlertDialogCancel>
            <AlertDialogAction
              disabled={remove.isPending}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
              onClick={(event) => {
                event.preventDefault();
                if (deleting)
                  remove.mutate(
                    { mode: deleting.planning_type, id: deleting.id },
                    { onSuccess: () => setDeleting(null) },
                  );
              }}
            >
              {remove.isPending ? '正在删除…' : '确认删除'}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </main>
  );
}
