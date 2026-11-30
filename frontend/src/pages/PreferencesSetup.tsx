import { useState, type FormEvent } from 'react';
import { ArrowLeft, Check } from 'lucide-react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import PreferencesSection from '@/components/shared/PreferencesSection';
import { ErrorNotice, Loading } from '@/components/shared/RequestFeedback';
import { useUpdateUserPreferences, useUserPreferences } from '@/hooks/use-api';
import { toast } from '@/hooks/use-toast';
import { safeNext } from '@/lib/auth';
import {
  hasIncompleteInput,
  preferenceFields,
  preferencePayload,
  type PreferenceEdits,
} from '@/lib/planning-form';

export default function PreferencesSetup() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const onboarding = params.get('start') === '1';
  const next = onboarding ? safeNext(params.get('next')) : '/user-center';
  const preferences = useUserPreferences();
  const save = useUpdateUserPreferences();
  const [edits, setEdits] = useState<PreferenceEdits>({});
  const [language, setLanguage] = useState<string>();
  const [error, setError] = useState('');
  const values = { ...preferenceFields(preferences.data), ...edits };

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (save.isPending || !preferences.data) return;
    if (hasIncompleteInput(event.currentTarget)) {
      setError('请检查预算金额。');
      return;
    }
    setError('');
    try {
      const payload = preferencePayload(edits, values);
      save.mutate(
        { ...payload, display_language: language?.trim() },
        {
          onSuccess() {
            toast({ title: '旅行偏好已保存' });
            navigate(next, { replace: onboarding });
          },
        },
      );
    } catch (error) {
      setError(error instanceof Error ? error.message : '请检查填写的偏好。');
    }
  }

  function skip() {
    setError('');
    save.mutate({}, { onSuccess: () => navigate(next, { replace: true }) });
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-7 sm:px-8 sm:py-10">
      {!onboarding && (
        <Link
          to="/user-center"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
        >
          <ArrowLeft className="size-4" aria-hidden /> 个人中心
        </Link>
      )}
      <header className="mb-6 mt-3">
        <h1 className="text-3xl font-bold sm:text-4xl">旅行偏好</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          创建行程时可沿用账户中的旅行偏好，也可以单独调整。
        </p>
      </header>

      {preferences.isPending && <Loading>正在读取偏好…</Loading>}
      {preferences.isError && (
        <ErrorNotice
          onRetry={() => void preferences.refetch()}
          busy={preferences.isFetching}
        >
          {preferences.error.message}
        </ErrorNotice>
      )}
      {preferences.data && (
        <form noValidate onSubmit={submit}>
          <fieldset
            disabled={save.isPending}
            className="min-w-0 space-y-6 rounded-xl border bg-card p-5 sm:p-6"
          >
            <PreferencesSection
              value={values}
              onChange={(patch) =>
                setEdits((current) => ({ ...current, ...patch }))
              }
              disabled={save.isPending}
            />
            <div className="max-w-sm space-y-2">
              <Label htmlFor="preference-language">语言偏好（账户资料）</Label>
              <Input
                id="preference-language"
                maxLength={128}
                value={language ?? preferences.data.display_language}
                onChange={(event) => setLanguage(event.target.value)}
              />
            </div>
            {(error || save.isError) && (
              <ErrorNotice>{error || save.error?.message}</ErrorNotice>
            )}
            <div className="flex flex-wrap items-center justify-end gap-3">
              {onboarding ? (
                <Button type="button" variant="outline" onClick={skip}>
                  暂时跳过
                </Button>
              ) : (
                <Button asChild variant="outline">
                  <Link to="/user-center">取消</Link>
                </Button>
              )}
              <Button type="submit" disabled={save.isPending}>
                <Check className="mr-2 size-4" aria-hidden />
                {save.isPending ? '保存中…' : '保存偏好'}
              </Button>
            </div>
          </fieldset>
        </form>
      )}
    </main>
  );
}
