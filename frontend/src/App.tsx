import { useEffect, useState, type ReactNode } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
  useSearchParams,
} from 'react-router-dom';
import ProtectedRoute from '@/components/auth/ProtectedRoute';
import NavigationHeader from '@/components/shared/NavigationHeader';
import { Loading } from '@/components/shared/RequestFeedback';
import { Toaster } from '@/components/ui/toaster';
import { TooltipProvider } from '@/components/ui/tooltip';
import { planningModes } from '@/constants/planning';
import { retryQuery, useUserInfo } from '@/hooks/use-api';
import { safeNext, useSessionToken } from '@/lib/auth';
import Index from './pages/Index';
import Login from './pages/Login';
import NotFound from './pages/NotFound';
import PlanningHistory from './pages/PlanningHistory';
import PlanningResult from './pages/PlanningResult';
import PlanningTask from './pages/PlanningTask';
import PreferencesSetup from './pages/PreferencesSetup';
import Register from './pages/Register';
import ResetPassword from './pages/ResetPassword';
import UserCenter from './pages/UserCenter';

function ScrollToPage() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (hash) {
      document.getElementById(hash.slice(1))?.scrollIntoView();
    } else {
      window.scrollTo(0, 0);
    }
  }, [pathname, hash]);
  return null;
}

function GuestsOnly({ children }: { children: ReactNode }) {
  const token = useSessionToken();
  const [params] = useSearchParams();
  const account = useUserInfo();
  if (!token) return children;
  const next = safeNext(params.get('next'));
  if (account.isPending) {
    return (
      <main className="mx-auto max-w-xl px-4 py-10">
        <Loading>正在读取账户…</Loading>
      </main>
    );
  }
  if (account.data?.preferences_configured === false) {
    return (
      <Navigate
        to={`/preferences-setup?${new URLSearchParams({ start: '1', next })}`}
        replace
      />
    );
  }
  return <Navigate to={next} replace />;
}

function SessionRoutes() {
  const [client] = useState(() => {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: retryQuery } },
    });
    queryClient.setQueryDefaults(['planning-draft'], { gcTime: Infinity });
    return queryClient;
  });

  useEffect(() => () => client.clear(), [client]);

  return (
    <QueryClientProvider client={client}>
      <TooltipProvider>
        <Toaster />
        <ScrollToPage />
        <NavigationHeader />
        <Routes>
          <Route path="/" element={<Index />} />
          <Route
            path="/login"
            element={
              <GuestsOnly>
                <Login />
              </GuestsOnly>
            }
          />
          <Route
            path="/register"
            element={
              <GuestsOnly>
                <Register />
              </GuestsOnly>
            }
          />
          <Route
            path="/reset-password"
            element={
              <GuestsOnly>
                <ResetPassword />
              </GuestsOnly>
            }
          />
          <Route
            path="/preferences-setup"
            element={
              <ProtectedRoute>
                <PreferencesSetup />
              </ProtectedRoute>
            }
          />
          <Route
            path="/user-center"
            element={
              <ProtectedRoute>
                <UserCenter />
              </ProtectedRoute>
            }
          />
          <Route
            path="/planning-stats"
            element={<Navigate to="/user-center#planning-stats" replace />}
          />
          <Route
            path="/planning-history"
            element={
              <ProtectedRoute>
                <PlanningHistory />
              </ProtectedRoute>
            }
          />
          {planningModes.flatMap((mode) => [
            <Route
              key={`${mode}-task`}
              path={`/${mode}/task`}
              element={
                <ProtectedRoute>
                  <PlanningTask key={mode} mode={mode} />
                </ProtectedRoute>
              }
            />,
            <Route
              key={`${mode}-list`}
              path={`/${mode}/list`}
              element={
                <Navigate to={`/planning-history?type=${mode}`} replace />
              }
            />,
            <Route
              key={`${mode}-result`}
              path={`/${mode}/result/:taskId`}
              element={
                <ProtectedRoute>
                  <PlanningResult mode={mode} />
                </ProtectedRoute>
              }
            />,
          ])}
          <Route path="*" element={<NotFound />} />
        </Routes>
      </TooltipProvider>
    </QueryClientProvider>
  );
}

function Session() {
  const token = useSessionToken();
  return <SessionRoutes key={token ?? 'guest'} />;
}

export default function App() {
  return (
    <BrowserRouter
      future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
    >
      <Session />
    </BrowserRouter>
  );
}
