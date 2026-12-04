import { useEffect, useState } from 'react';
import { getAnalytics } from './api/analytics';
import type { Analytics } from './api/analytics';
import { useAuth } from './AuthContext';

type State = { status: 'loading' } | { status: 'error' } | { status: 'ready'; data: Analytics };

export function AnalyticsPanel({ revision }: { revision: number }) {
  const [state, setState] = useState<State>({ status: 'loading' });
  const { apiFetch } = useAuth();
  useEffect(() => {
    const controller = new AbortController();
    setState({ status: 'loading' });
    getAnalytics(apiFetch, controller.signal).then((data) => {
      if (!controller.signal.aborted) setState({ status: 'ready', data });
    }).catch(() => {
      if (!controller.signal.aborted) setState({ status: 'error' });
    });
    return () => controller.abort();
  }, [revision, apiFetch]);

  if (state.status === 'loading') return <p className="state-message" role="status">Loading analytics...</p>;
  if (state.status === 'error') return <p className="state-message error" role="alert">Analytics are unavailable. Please try again later.</p>;
  const { data } = state;
  return (
    <div className="analytics-grid">
      <section className="analytics-card" aria-labelledby="device-analytics-title">
        <h2 id="device-analytics-title">Device Analytics</h2>
        {data.total_devices === 0 && <p>No devices registered yet.</p>}
        {data.by_type.map((row) => {
          const total = row.online + row.offline;
          return (
            <div className="analytics-type" key={row.device_type}>
              <div className="analytics-type-label"><strong>{row.device_type}</strong><span>{row.online} online · {row.offline} offline</span></div>
              <div className="analytics-bar" role="img" aria-label={`${row.device_type}: ${row.online} online, ${row.offline} offline`}>
                <span className="analytics-online" style={{ width: `${total ? row.online / total * 100 : 0}%` }} />
                <span className="analytics-offline" style={{ width: `${total ? row.offline / total * 100 : 0}%` }} />
              </div>
            </div>
          );
        })}
      </section>
      <section className="analytics-card" aria-labelledby="alert-analytics-title">
        <h2 id="alert-analytics-title">Alert Analytics</h2>
        <p><strong>{data.total_alerts}</strong> total alerts · <strong>{data.repeated_alert_devices.length}</strong> repeated-alert devices</p>
        <h3>Repeated-alert devices</h3>
        {data.repeated_alert_devices.length === 0 ? <p>No repeated alerts.</p> : (
          <div className="table-scroll" tabIndex={0} role="region" aria-label="Repeated-alert devices">
            <table><thead><tr><th>Device</th><th>Alerts</th></tr></thead><tbody>
              {data.repeated_alert_devices.map((row) => <tr key={row.device_id}><td>{row.name} ({row.device_id})</td><td>{row.alert_count}</td></tr>)}
            </tbody></table>
          </div>
        )}
        <h3>Latest alerts</h3>
        {data.latest_alerts.length === 0 ? <p>No alerts yet.</p> : (
          <ul className="latest-alerts">{data.latest_alerts.map((alert) => (
            <li key={alert.id}><strong>{alert.name}</strong> ({alert.device_id})<br />{alert.message}<br /><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></li>
          ))}</ul>
        )}
        <p className="analytics-note">Latest alert per device, up to 10 devices.</p>
      </section>
    </div>
  );
}
