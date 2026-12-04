import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';

type User = { username: string; role: 'admin' | 'viewer'; is_active: boolean };
export type ApiFetch = (path: string, init?: RequestInit) => Promise<Response>;
type Auth = { user: User | null; login: (username: string, password: string) => Promise<void>; logout: () => void; apiFetch: ApiFetch };
const AuthContext = createContext<Auth | null>(null);

function isUser(value: unknown): value is User {
  if (!value || typeof value !== 'object') return false;
  const user = value as Record<string, unknown>;
  return typeof user.username === 'string' && (user.role === 'admin' || user.role === 'viewer') && user.is_active === true;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const tokenRef = useRef<string | null>(null);
  const generation = useRef(0);
  const logout = useCallback(() => {
    generation.current += 1;
    tokenRef.current = null;
    setUser(null);
  }, []);

  const apiFetch = useCallback<ApiFetch>(async (path, init = {}) => {
    if (!path.startsWith('/') || path.startsWith('//')) throw new Error('Invalid API path.');
    if (new URL(path, window.location.origin).origin !== window.location.origin) throw new Error('Invalid API origin.');
    const token = tokenRef.current;
    if (!token) throw new Error('Please sign in.');
    const headers = new Headers(init.headers);
    headers.set('Authorization', `Bearer ${token}`);
    const response = await fetch(path, { ...init, headers });
    if (response.status === 401 && tokenRef.current === token) logout();
    return response;
  }, [logout]);

  const login = useCallback(async (username: string, password: string) => {
    const current = ++generation.current;
    const response = await fetch('/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    if (!response.ok) throw new Error('Unable to sign in. Check your credentials and try again.');
    const tokenData: unknown = await response.json();
    if (!tokenData || typeof tokenData !== 'object' || !('access_token' in tokenData) || typeof tokenData.access_token !== 'string') {
      throw new Error('Invalid sign-in response.');
    }
    const token = tokenData.access_token;
    const profileResponse = await fetch('/auth/me', { headers: { Authorization: `Bearer ${token}` } });
    if (!profileResponse.ok) throw new Error('Unable to sign in. Please try again.');
    const profile: unknown = await profileResponse.json();
    if (!isUser(profile)) throw new Error('Invalid profile response.');
    if (generation.current === current) {
      tokenRef.current = token;
      setUser(profile);
    }
  }, []);
  const value = useMemo(() => ({ user, login, logout, apiFetch }), [user, login, logout, apiFetch]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): Auth {
  const value = useContext(AuthContext);
  if (!value) throw new Error('AuthProvider is missing.');
  return value;
}
