export type Device = {
  device_id: string;
  name: string;
  device_type: 'router' | 'switch' | 'server';
  ip_address: string;
  status: 'online' | 'offline';
};

export type DeviceFilters = {
  search?: string;
  status?: Device['status'] | '';
  device_type?: Device['device_type'] | '';
};

function isDevice(value: unknown): value is Device {
  if (typeof value !== 'object' || value === null) return false;
  const device = value as Record<string, unknown>;
  return typeof device.device_id === 'string'
    && typeof device.name === 'string'
    && typeof device.ip_address === 'string'
    && ['router', 'switch', 'server'].includes(String(device.device_type))
    && ['online', 'offline'].includes(String(device.status));
}

async function readResponse(response: Response): Promise<unknown> {
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data && typeof data === 'object' && 'detail' in data ? data.detail : null;
    if (typeof detail === 'string') throw new Error(detail);
    if (Array.isArray(detail)) {
      const messages = detail.map((item: unknown) => {
        if (!item || typeof item !== 'object') return '';
        const error = item as Record<string, unknown>;
        const field = Array.isArray(error.loc) ? String(error.loc.at(-1)) : 'Device';
        return typeof error.msg === 'string' ? `${field}: ${error.msg}` : '';
      }).filter(Boolean);
      if (messages.length) throw new Error(messages.join('; '));
    }
    throw new Error(`Device request failed (HTTP ${response.status}). Please try again.`);
  }
  return data;
}

export async function getDevices(
  apiFetch: ApiFetch, signal: AbortSignal, filters: DeviceFilters = {},
): Promise<Device[]> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  const query = params.toString();
  const response = await apiFetch(`/devices${query ? `?${query}` : ''}`, { signal });
  const data = await readResponse(response);
  if (!Array.isArray(data) || !data.every(isDevice)) throw new Error('Invalid device response.');
  return data;
}

export async function registerDevice(apiFetch: ApiFetch, device: Device, signal: AbortSignal): Promise<Device> {
  const response = await apiFetch('/devices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(device),
    signal,
  });
  const data = await readResponse(response);
  if (!isDevice(data)) throw new Error('Invalid registration response.');
  return data;
}

export async function updateDeviceStatus(apiFetch: ApiFetch, device: Device): Promise<Device> {
  const response = await apiFetch(`/devices/${encodeURIComponent(device.device_id)}/status`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status: device.status === 'online' ? 'offline' : 'online' }),
  });
  const data = await readResponse(response);
  if (!isDevice(data)) throw new Error('Invalid status response.');
  return data;
}
import type { ApiFetch } from '../AuthContext';
