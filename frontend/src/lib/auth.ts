import { useSyncExternalStore } from 'react';

const SESSION_EVENT = 'travelplanner:session';

export function getToken() {
  return localStorage.getItem('token');
}

export function setToken(token: string | null) {
  if (token) {
    localStorage.setItem('token', token);
  } else {
    localStorage.removeItem('token');
  }
  window.dispatchEvent(new Event(SESSION_EVENT));
}

function subscribe(callback: () => void) {
  function onStorage(event: StorageEvent) {
    if (event.key === 'token' || event.key === null) callback();
  }
  window.addEventListener(SESSION_EVENT, callback);
  window.addEventListener('storage', onStorage);
  return () => {
    window.removeEventListener(SESSION_EVENT, callback);
    window.removeEventListener('storage', onStorage);
  };
}

export function useSessionToken() {
  return useSyncExternalStore(subscribe, getToken);
}

export function signOut(passwordChanged = false) {
  setToken(null);
  window.location.replace(
    passwordChanged ? '/login?password-changed=1' : '/login',
  );
}

export function safeNext(next: string | null) {
  if (!next?.startsWith('/')) return '/';
  try {
    const destination = new URL(next, window.location.origin);
    if (
      destination.origin === window.location.origin &&
      !destination.pathname.startsWith('//')
    ) {
      return destination.pathname + destination.search + destination.hash;
    }
  } catch {
    return '/';
  }
  return '/';
}

export function loginPath(next: string) {
  return `/login?${new URLSearchParams({ next })}`;
}
