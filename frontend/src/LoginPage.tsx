import { useState } from 'react';
import type { FormEvent } from 'react';
import { useAuth } from './AuthContext';

export function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      await login(username.trim(), password);
      setPassword('');
    } catch {
      setError('Unable to sign in. Check your credentials and connection, then try again.');
    } finally {
      setLoading(false);
    }
  }
  return <main className="login-shell">
    <form className="login-card" onSubmit={(event) => void submit(event)} aria-busy={loading}>
      <p className="login-brand">NetPulse</p>
      <h1>Sign in</h1>
      <p>Access your network operations dashboard.</p>
      <div className="form-field"><label htmlFor="username">Username</label><input id="username" autoComplete="username" required value={username} onChange={(event) => setUsername(event.target.value)} /></div>
      <div className="form-field"><label htmlFor="password">Password</label><input id="password" type={show ? 'text' : 'password'} autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} /></div>
      <label className="show-password"><input type="checkbox" checked={show} onChange={(event) => setShow(event.target.checked)} /> Show password</label>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="primary-button login-submit" type="submit" disabled={loading}>{loading ? 'Signing in...' : 'Sign in'}</button>
    </form>
  </main>;
}
