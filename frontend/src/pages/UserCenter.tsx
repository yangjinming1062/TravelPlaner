import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import {
  ChevronDown,
  ChevronRight,
  Heart,
  History,
  LockKeyhole,
  LogOut,
  Settings2,
  UserRound,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { changePassword } from '@/api/user';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ErrorNotice, Loading } from '@/components/shared/RequestFeedback';
import { PLANNING_MODES, planningModes } from '@/constants/planning';
import {
  usePlanningStats,
  useUpdateUserProfile,
  useUserProfile,
} from '@/hooks/use-api';
import { toast } from '@/hooks/use-toast';
import {
  emailPattern,
  phonePattern,
  validNewPassword,
} from '@/lib/account-form';
import { signOut } from '@/lib/auth';
import type { UpdateUserProfile, UserProfile } from '@/types/user';

const sectionClass = 'space-y-5 rounded-xl border bg-card p-5 sm:p-6';

function ProfileEditor({ user }: { user: UserProfile }) {
  const updateProfile = useUpdateUserProfile();
  const [changes, setChanges] = useState<UpdateUserProfile>({});
  const [error, setError] = useState('');
  const value = { ...user, ...changes };
  const edited = Object.keys(changes).length > 0;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (updateProfile.isPending || !edited) return;
    const { nickname, phone, email, gender } = changes;
    if (phone !== undefined && !phonePattern.test(phone.trim()))
      return setError('请输入有效手机号，可填写国际区号。');
    if (email?.trim() && !emailPattern.test(email.trim()))
      return setError('请输入有效邮箱。');
    setError('');
    updateProfile.mutate(
      {
        nickname: nickname?.trim(),
        phone: phone?.trim(),
        email: email?.trim(),
        gender: gender?.trim(),
      },
      {
        onSuccess() {
          setChanges({});
          toast({ title: '个人资料已保存' });
        },
      },
    );
  }

  return (
    <section className={sectionClass} aria-labelledby="profile-heading">
      <div className="flex items-start gap-3">
        <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-muted text-primary">
          <UserRound className="size-5" aria-hidden />
        </span>
        <div className="min-w-0">
          <h2 id="profile-heading" className="text-lg font-semibold">
            个人资料
          </h2>
          <p className="break-all text-sm text-muted-foreground">
            @{user.username}
          </p>
        </div>
      </div>
      <form noValidate onSubmit={submit}>
        <fieldset disabled={updateProfile.isPending} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="profile-nickname">昵称</Label>
              <Input
                id="profile-nickname"
                maxLength={128}
                value={value.nickname}
                onChange={(event) =>
                  setChanges({ ...changes, nickname: event.target.value })
                }
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="profile-phone">手机号</Label>
              <Input
                id="profile-phone"
                autoComplete="tel"
                type="tel"
                maxLength={23}
                value={value.phone}
                onChange={(event) =>
                  setChanges({ ...changes, phone: event.target.value })
                }
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="profile-email">邮箱</Label>
              <Input
                id="profile-email"
                autoComplete="email"
                type="email"
                maxLength={254}
                value={value.email}
                onChange={(event) =>
                  setChanges({ ...changes, email: event.target.value })
                }
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="profile-gender">性别（选填）</Label>
              <Input
                id="profile-gender"
                maxLength={32}
                value={value.gender}
                onChange={(event) =>
                  setChanges({ ...changes, gender: event.target.value })
                }
              />
            </div>
          </div>
          <p className="text-sm text-muted-foreground">
            绑定邮箱后，可通过邮件验证码重置密码。
          </p>
          {(error || updateProfile.isError) && (
            <ErrorNotice>{error || updateProfile.error?.message}</ErrorNotice>
          )}
          <div className="flex flex-wrap justify-end gap-2">
            {edited && (
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setChanges({});
                  setError('');
                  updateProfile.reset();
                }}
              >
                取消修改
              </Button>
            )}
            <Button type="submit" disabled={!edited}>
              {updateProfile.isPending ? '保存中…' : '保存资料'}
            </Button>
          </div>
        </fieldset>
      </form>
    </section>
  );
}

function PasswordEditor() {
  const [form, setForm] = useState({ old: '', next: '', confirm: '' });
  const [error, setError] = useState('');
  const change = useMutation({ mutationFn: changePassword });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (change.isPending) return;
    if (!form.old) return setError('请输入当前密码。');
    if (!validNewPassword(form.next))
      return setError('新密码长度须为 6 至 256 个字符。');
    if (form.next !== form.confirm) return setError('两次输入的新密码不一致。');
    setError('');
    change.mutate(
      { old: form.old, new: form.next },
      {
        onSuccess: () => signOut(true),
      },
    );
  }

  return (
    <details className="group rounded-xl border bg-card">
      <summary className="flex cursor-pointer list-none items-center justify-between gap-3 p-5 [&::-webkit-details-marker]:hidden sm:p-6">
        <span className="flex items-center gap-2 font-semibold">
          <LockKeyhole className="size-5 text-primary" aria-hidden /> 修改密码
        </span>
        <ChevronDown
          className="size-5 text-muted-foreground transition-transform group-open:rotate-180"
          aria-hidden
        />
      </summary>
      <form noValidate onSubmit={submit} className="border-t p-5 sm:p-6">
        <fieldset disabled={change.isPending} className="space-y-4">
          <p className="text-sm text-muted-foreground">
            密码修改后，需要使用新密码重新登录。
          </p>
          <div className="space-y-2">
            <Label htmlFor="old-password">当前密码</Label>
            <Input
              id="old-password"
              type="password"
              autoComplete="current-password"
              maxLength={256}
              value={form.old}
              onChange={(event) =>
                setForm({ ...form, old: event.target.value })
              }
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="new-password">新密码</Label>
              <Input
                id="new-password"
                type="password"
                autoComplete="new-password"
                maxLength={256}
                value={form.next}
                onChange={(event) =>
                  setForm({ ...form, next: event.target.value })
                }
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="confirm-password">确认新密码</Label>
              <Input
                id="confirm-password"
                type="password"
                autoComplete="new-password"
                maxLength={256}
                value={form.confirm}
                onChange={(event) =>
                  setForm({ ...form, confirm: event.target.value })
                }
              />
            </div>
          </div>
          {(error || change.isError) && (
            <ErrorNotice>{error || change.error?.message}</ErrorNotice>
          )}
          <div className="flex justify-end">
            <Button type="submit">
              {change.isPending ? '修改中…' : '保存新密码'}
            </Button>
          </div>
        </fieldset>
      </form>
    </details>
  );
}

function PlanningStats() {
  const stats = usePlanningStats();
  return (
    <section
      id="planning-stats"
      className={sectionClass}
      aria-labelledby="stats-heading"
    >
      <h2 id="stats-heading" className="text-lg font-semibold">
        规划统计
      </h2>
      {stats.isPending && <Loading>正在读取统计…</Loading>}
      {stats.isError && (
        <ErrorNotice
          onRetry={() => void stats.refetch()}
          busy={stats.isFetching}
        >
          {stats.error.message}
        </ErrorNotice>
      )}
      {stats.data && (
        <>
          <dl className="grid grid-cols-2 gap-2">
            <div className="rounded-lg bg-muted/60 p-3">
              <dt className="text-sm text-muted-foreground">全部规划</dt>
              <dd className="mt-1 text-2xl font-bold tabular-nums">
                {stats.data.total_plans}
              </dd>
            </div>
            <div className="rounded-lg bg-muted/60 p-3">
              <dt className="text-sm text-muted-foreground">已收藏</dt>
              <dd className="mt-1 text-2xl font-bold tabular-nums">
                {stats.data.favorited_plans}
              </dd>
            </div>
          </dl>
          <div className="divide-y">
            {planningModes.map((mode) => (
              <Link
                key={mode}
                to={`/planning-history?type=${mode}`}
                className="flex justify-between gap-3 py-2.5 text-sm hover:text-primary hover:underline"
              >
                <span>{PLANNING_MODES[mode].title}</span>
                <span className="tabular-nums font-semibold">
                  {stats.data.mode_distribution[mode]}
                </span>
              </Link>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

export default function UserCenter() {
  const profile = useUserProfile();

  return (
    <main className="mx-auto max-w-6xl space-y-6 px-4 py-7 sm:px-8 sm:py-10">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <h1 className="text-3xl font-bold sm:text-4xl">个人中心</h1>
        <Button type="button" variant="outline" onClick={() => signOut()}>
          <LogOut className="mr-2 size-4" aria-hidden /> 退出登录
        </Button>
      </header>
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="space-y-5">
          {profile.isPending && <Loading>正在读取个人资料…</Loading>}
          {profile.isError && (
            <ErrorNotice
              onRetry={() => void profile.refetch()}
              busy={profile.isFetching}
            >
              {profile.error.message}
            </ErrorNotice>
          )}
          {profile.data && <ProfileEditor user={profile.data} />}
          <PasswordEditor />
        </div>
        <aside className="space-y-5">
          <div className="divide-y rounded-xl border bg-card px-5">
            <Link
              to="/preferences-setup"
              className="flex items-center gap-2 py-3.5 text-sm font-medium hover:text-primary"
            >
              <Settings2 className="size-4 text-primary" aria-hidden /> 旅行偏好{' '}
              <ChevronRight className="ml-auto size-4" aria-hidden />
            </Link>
            <Link
              to="/planning-history"
              className="flex items-center gap-2 py-3.5 text-sm font-medium hover:text-primary"
            >
              <History className="size-4 text-primary" aria-hidden /> 规划历史{' '}
              <ChevronRight className="ml-auto size-4" aria-hidden />
            </Link>
            <Link
              to="/planning-history?favorites=1"
              className="flex items-center gap-2 py-3.5 text-sm font-medium hover:text-primary"
            >
              <Heart className="size-4 text-primary" aria-hidden /> 我的收藏{' '}
              <ChevronRight className="ml-auto size-4" aria-hidden />
            </Link>
          </div>
          <PlanningStats />
        </aside>
      </div>
    </main>
  );
}
