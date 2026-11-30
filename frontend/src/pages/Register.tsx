import { useState, type FormEvent } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Link, useSearchParams } from 'react-router-dom';
import { register } from '@/api/user';
import AuthFrame from '@/components/auth/AuthFrame';
import { ErrorNotice } from '@/components/shared/RequestFeedback';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  emailPattern,
  phonePattern,
  validNewPassword,
} from '@/lib/account-form';
import { loginPath, safeNext, setToken } from '@/lib/auth';

export default function Register() {
  const [params] = useSearchParams();
  const next = safeNext(params.get('next'));
  const [form, setForm] = useState({
    username: '',
    phone: '',
    email: '',
    password: '',
    confirm: '',
  });
  const [error, setError] = useState('');
  const registration = useMutation({ mutationFn: register });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (registration.isPending) return;
    const username = form.username.trim();
    const phone = form.phone.trim();
    const email = form.email.trim();
    if (!username) return setError('请输入用户名。');
    if (!phonePattern.test(phone))
      return setError('请输入有效手机号，可填写国际区号。');
    if (email && !emailPattern.test(email)) return setError('请输入有效邮箱。');
    if (!validNewPassword(form.password))
      return setError('密码长度须为 6 至 256 个字符。');
    if (form.password !== form.confirm)
      return setError('两次输入的密码不一致。');
    setError('');
    registration.mutate(
      { username, phone, email: email || undefined, password: form.password },
      {
        onSuccess: ({ token }) => setToken(token),
      },
    );
  }

  return (
    <AuthFrame
      title="注册账号"
      description="绑定邮箱后，可以使用邮件验证码重置密码。"
    >
      <form noValidate onSubmit={submit} className="space-y-4">
        <div className="space-y-2">
          <Label htmlFor="register-name">用户名</Label>
          <Input
            id="register-name"
            maxLength={128}
            autoComplete="username"
            required
            value={form.username}
            onChange={(event) =>
              setForm({ ...form, username: event.target.value })
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="register-phone">手机号</Label>
          <Input
            id="register-phone"
            type="tel"
            maxLength={23}
            autoComplete="tel"
            required
            value={form.phone}
            onChange={(event) =>
              setForm({ ...form, phone: event.target.value })
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="register-email">邮箱（选填）</Label>
          <Input
            id="register-email"
            type="email"
            maxLength={254}
            autoComplete="email"
            value={form.email}
            onChange={(event) =>
              setForm({ ...form, email: event.target.value })
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="register-password">密码</Label>
          <Input
            id="register-password"
            type="password"
            maxLength={256}
            autoComplete="new-password"
            required
            placeholder="至少 6 个字符"
            value={form.password}
            onChange={(event) =>
              setForm({ ...form, password: event.target.value })
            }
          />
        </div>
        <div className="space-y-2">
          <Label htmlFor="register-confirm">确认密码</Label>
          <Input
            id="register-confirm"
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
        {(error || registration.isError) && (
          <ErrorNotice>{error || registration.error?.message}</ErrorNotice>
        )}
        <Button
          type="submit"
          className="w-full"
          disabled={registration.isPending}
        >
          {registration.isPending ? '注册中…' : '注册'}
        </Button>
        <p className="text-center text-sm text-muted-foreground">
          已有账号？{' '}
          <Link
            className="font-medium text-primary hover:underline"
            to={loginPath(next)}
          >
            返回登录
          </Link>
        </p>
      </form>
    </AuthFrame>
  );
}
