import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { resetPassword, sendResetCode } from '@/api/user';
import AuthFrame from '@/components/auth/AuthFrame';
import { ErrorNotice } from '@/components/shared/RequestFeedback';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { validNewPassword } from '@/lib/account-form';
import { loginPath, safeNext, setToken } from '@/lib/auth';

export default function ResetPassword() {
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  const [form, setForm] = useState({
    username: '',
    captcha: '',
    password: '',
    confirm: '',
  });
  const [error, setError] = useState('');
  const send = useMutation({ mutationFn: sendResetCode });
  const reset = useMutation({ mutationFn: resetPassword });
  const busy = send.isPending || reset.isPending;

  function requestCode() {
    const username = form.username.trim();
    if (busy) return;
    setError('');
    if (!username) return setError('请输入绑定邮箱的账号。');
    reset.reset();
    send.mutate(username);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const username = form.username.trim();
    if (!username) return setError('请输入绑定邮箱的账号。');
    if (!/^\d{6}$/.test(form.captcha.trim()))
      return setError('请输入 6 位邮件验证码。');
    if (!validNewPassword(form.password))
      return setError('密码长度须为 6 至 256 个字符。');
    if (form.password !== form.confirm)
      return setError('两次输入的密码不一致。');

    setError('');
    reset.mutate(
      { username, captcha: form.captcha.trim(), password: form.password },
      {
        onSuccess: ({ token }) => setToken(token),
      },
    );
  }

  return (
    <AuthFrame title="重置密码" description="验证码将发送到账号已绑定的邮箱。">
      <form noValidate onSubmit={submit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="reset-account">账号</Label>
          <Input
            id="reset-account"
            maxLength={254}
            autoComplete="username"
            required
            placeholder="用户名、手机号或邮箱"
            value={form.username}
            onChange={(event) =>
              setForm({ ...form, username: event.target.value })
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="reset-code">邮件验证码</Label>
          <div className="flex flex-wrap gap-2 sm:flex-nowrap">
            <Input
              id="reset-code"
              className="min-w-0 flex-1"
              inputMode="numeric"
              maxLength={6}
              autoComplete="one-time-code"
              required
              value={form.captcha}
              onChange={(event) =>
                setForm({ ...form, captcha: event.target.value })
              }
            />
            <Button
              type="button"
              variant="outline"
              disabled={busy}
              onClick={requestCode}
            >
              {send.isPending ? '发送中…' : '发送验证码'}
            </Button>
          </div>
          {send.isSuccess && send.variables === form.username.trim() && (
            <p role="status" className="text-sm text-primary">
              {send.data.message}
            </p>
          )}
        </div>
        <div className="space-y-2">
          <Label htmlFor="reset-password">新密码</Label>
          <Input
            id="reset-password"
            type="password"
            maxLength={256}
            autoComplete="new-password"
            placeholder="至少 6 个字符"
            required
            value={form.password}
            onChange={(event) =>
              setForm({ ...form, password: event.target.value })
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="reset-confirm">确认新密码</Label>
          <Input
            id="reset-confirm"
            type="password"
            maxLength={256}
            autoComplete="new-password"
            required
            value={form.confirm}
            onChange={(event) =>
              setForm({ ...form, confirm: event.target.value })
            }
          />
        </div>
        {(error || reset.isError || send.isError) && (
          <ErrorNotice>
            {error || reset.error?.message || send.error?.message}
          </ErrorNotice>
        )}
        <Button type="submit" className="w-full" disabled={busy}>
          {reset.isPending ? '重置中…' : '重置密码并登录'}
        </Button>
        <p className="text-center">
          <Link
            to={loginPath(next)}
            className="text-sm font-medium text-primary hover:underline"
          >
            返回登录
          </Link>
        </p>
      </form>
    </AuthFrame>
  );
}
