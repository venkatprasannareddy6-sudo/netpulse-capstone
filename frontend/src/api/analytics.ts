import type { Device } from './devices';
import type { ApiFetch } from '../AuthContext';

type AlertCount = { device_id: string; name: string; alert_count: number };
type LatestAlert = { id: number; device_id: string; name: string; message: string; timestamp: string };
export type Analytics = {
  total_devices: number;
  online_count: number;
  offline_count: number;
  by_type: { device_type: Device['device_type']; online: number; offline: number }[];
  total_alerts: number;
  alerts_per_device: AlertCount[];
  repeated_alert_devices: AlertCount[];
  latest_alerts: LatestAlert[];
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isAlertCount(value: unknown): value is AlertCount {
  return isRecord(value) && typeof value.device_id === 'string'
    && typeof value.name === 'string' && typeof value.alert_count === 'number';
}

function isAnalytics(value: unknown): value is Analytics {
  return isRecord(value)
    && typeof value.total_devices === 'number'
    && typeof value.online_count === 'number'
    && typeof value.offline_count === 'number'
    && typeof value.total_alerts === 'number'
    && Array.isArray(value.by_type)
    && value.by_type.every((row: unknown) => isRecord(row)
      && ['router', 'switch', 'server'].includes(String(row.device_type))
      && typeof row.online === 'number' && typeof row.offline === 'number')
    && Array.isArray(value.alerts_per_device) && value.alerts_per_device.every(isAlertCount)
    && Array.isArray(value.repeated_alert_devices) && value.repeated_alert_devices.every(isAlertCount)
    && Array.isArray(value.latest_alerts)
    && value.latest_alerts.every((row: unknown) => isRecord(row)
      && typeof row.id === 'number' && typeof row.device_id === 'string'
      && typeof row.name === 'string' && typeof row.message === 'string'
      && typeof row.timestamp === 'string');
}

export async function getAnalytics(apiFetch: ApiFetch, signal: AbortSignal): Promise<Analytics> {
  const response = await apiFetch('/analytics/devices', { signal });
  if (!response.ok) throw new Error(`Analytics request failed (HTTP ${response.status}).`);
  const data: unknown = await response.json();
  if (!isAnalytics(data)) throw new Error('Invalid analytics response.');
  return data;
}
