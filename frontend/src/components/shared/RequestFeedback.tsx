import type { ReactNode } from 'react';
import { CircleAlert, LoaderCircle } from 'lucide-react';
import { Button } from '@/components/ui/button';

export function Loading({ children }: { children: ReactNode }) {
  return (
    <div
      role="status"
      className="flex items-center justify-center gap-2 rounded-xl border bg-card p-10 text-sm text-muted-foreground"
    >
      <LoaderCircle
        className="size-5 shrink-0 animate-spin motion-reduce:animate-none text-primary"
        aria-hidden
      />
      {children}
    </div>
  );
}

export function ErrorNotice({
  children,
  onRetry,
  busy = false,
}: {
  children: ReactNode;
  onRetry?: () => void;
  busy?: boolean;
}) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900"
    >
      <CircleAlert className="size-4 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 break-words">{children}</div>
      {onRetry && (
        <Button
          type="button"
          size="sm"
          variant="outline"
          onClick={onRetry}
          disabled={busy}
        >
          重试
        </Button>
      )}
    </div>
  );
}
