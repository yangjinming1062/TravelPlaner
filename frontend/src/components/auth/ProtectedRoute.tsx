import type { ReactNode } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { loginPath, useSessionToken } from '@/lib/auth';

export default function ProtectedRoute({ children }: { children: ReactNode }) {
  const { pathname, search, hash } = useLocation();
  const token = useSessionToken();
  return token ? (
    children
  ) : (
    <Navigate to={loginPath(pathname + search + hash)} replace />
  );
}
