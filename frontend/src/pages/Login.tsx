import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { login } from '@/api/user';
import AuthFrame from '@/components/auth/AuthFrame';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { ErrorNotice } from '@/components/shared/RequestFeedback';
import { safeNext, setToken } from '@/lib/auth';

export default function Login() {
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  const nextQuery = next === '/' ? '' : `?${new URLSearchParams({ next })}`;
  const loggedIn = useMutation({ mutationFn: login });
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loggedIn.isPending) return;
    setError('');
    if (!username.trim() || !password) {
      setError('请输入账号和密码。');
      return;
    }
    loggedIn.mutate(
      { username: username.trim(), password },
      {
        onSuccess: ({ token }) => setToken(token),
      },
    );
  }

  return (
    <AuthFrame
      title="登录"
      description="登录后可以生成行程、收藏方案和查看规划历史。"
    >
      <form noValidate onSubmit={submit} className="space-y-4">
        {params.get('password-changed') === '1' && (
          <p
            role="status"
            className="rounded-md bg-muted p-3 text-sm text-primary"
          >
            密码已修改，请使用新密码登录。
          </p>
        )}
        <div className="space-y-2">
          <Label htmlFor="account">账号</Label>
          <Input
            id="account"
            autoComplete="username"
            maxLength={254}
            required
            placeholder="用户名、手机号或邮箱"
            value={username}
            onChange={(event) => setUsername(event.target.value)}
          />
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between gap-2">
            <Label htmlFor="login-password">密码</Label>
            <Link
              to={`/reset-password${nextQuery}`}
              className="text-sm font-medium text-primary hover:underline"
            >
              忘记密码？
            </Link>
          </div>
          <Input
            id="login-password"
            type="password"
            autoComplete="current-password"
            maxLength={256}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </div>
        {(error || loggedIn.isError) && (
          <ErrorNotice>{error || loggedIn.error?.message}</ErrorNotice>
        )}
        <Button type="submit" className="w-full" disabled={loggedIn.isPending}>
          {loggedIn.isPending ? '登录中…' : '登录'}
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          还没有账号？{' '}
          <Link
            className="font-medium text-primary hover:underline"
            to={`/register${nextQuery}`}
          >
            注册账号
          </Link>
        </p>
      </form>
    </AuthFrame>
  );
}
