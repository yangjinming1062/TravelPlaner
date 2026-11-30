import { Compass, History, UserRound } from 'lucide-react';
import { Link, NavLink } from 'react-router-dom';
import { useUserInfo } from '@/hooks/use-api';
import { useSessionToken } from '@/lib/auth';
import { Button } from '@/components/ui/button';
import { cn } from '@/lib/utils';

const navigationClass = ({ isActive }: { isActive: boolean }) =>
  cn(
    'inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-2 text-sm font-medium hover:bg-muted sm:px-3',
    isActive ? 'text-primary' : 'text-muted-foreground',
  );

export default function NavigationHeader() {
  const token = useSessionToken();
  const { data: user } = useUserInfo();

  return (
    <header className="print:hidden border-b border-border bg-card">
      <div className="mx-auto flex min-h-16 max-w-7xl flex-wrap items-center justify-between gap-x-2 gap-y-1 px-4 py-2 sm:px-8">
        <Link
          to="/"
          className="inline-flex items-center gap-2 font-bold text-foreground"
        >
          <span className="grid size-8 place-items-center rounded-lg bg-primary text-primary-foreground">
            <Compass className="size-5" aria-hidden />
          </span>
          <span>旅行规划</span>
        </Link>
        <nav aria-label="主导航" className="flex items-center gap-1 sm:gap-2">
          {token ? (
            <>
              <NavLink to="/planning-history" className={navigationClass}>
                <History className="size-4" aria-hidden /> 规划历史
              </NavLink>
              <NavLink to="/user-center" className={navigationClass}>
                <UserRound className="size-4" aria-hidden />
                <span className="max-w-24 truncate sm:max-w-44">
                  {user?.nickname || '个人中心'}
                </span>
              </NavLink>
            </>
          ) : (
            <>
              <Button asChild size="sm" variant="ghost">
                <Link to="/login">登录</Link>
              </Button>
              <Button asChild size="sm">
                <Link to="/register">注册</Link>
              </Button>
            </>
          )}
        </nav>
      </div>
    </header>
  );
}
