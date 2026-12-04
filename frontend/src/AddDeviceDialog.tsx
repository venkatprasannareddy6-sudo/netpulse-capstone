import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { LoaderCircle, Plus, X } from 'lucide-react';
import { registerDevice } from './api/devices';
import type { Device } from './api/devices';
import { useAuth } from './AuthContext';

type Props = { onClose: () => void; onRegistered: (device: Device) => void };
type FieldErrors = Partial<Record<keyof Device, string>>;

export function AddDeviceDialog({ onClose, onRegistered }: Props) {
  const { apiFetch } = useAuth();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const controllerRef = useRef<AbortController | null>(null);
  const [device, setDevice] = useState<Device>({
    device_id: '', name: '', device_type: 'router', ip_address: '', status: 'online',
  });
  const [errors, setErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState('');
  const [pending, setPending] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    dialog?.showModal();
    dialog?.querySelector<HTMLInputElement>('input')?.focus();
    return () => {
      controllerRef.current?.abort();
      dialog?.close();
    };
  }, []);

  function updateField(field: keyof Device, value: string) {
    setDevice((current) => ({ ...current, [field]: value }));
    setErrors((current) => ({ ...current, [field]: undefined }));
    setApiError('');
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const payload = { ...device, device_id: device.device_id.trim(), name: device.name.trim(), ip_address: device.ip_address.trim() };
    const validation: FieldErrors = {};
    if (!payload.device_id) validation.device_id = 'Enter a device ID.';
    if (!payload.name) validation.name = 'Enter a device name.';
    const octets = payload.ip_address.split('.');
    if (octets.length !== 4 || !octets.every((octet) => /^(0|[1-9]\d{0,2})$/.test(octet) && Number(octet) <= 255)) {
      validation.ip_address = 'Enter a valid IPv4 address.';
    }
    setErrors(validation);
    if (Object.keys(validation).length) return;
    setPending(true);
    setApiError('');
    const controller = new AbortController();
    controllerRef.current = controller;
    try {
      const registered = await registerDevice(apiFetch, payload, controller.signal);
      if (!controller.signal.aborted) onRegistered(registered);
    } catch (error) {
      if (!controller.signal.aborted) {
        setApiError(error instanceof Error && error.message !== 'Failed to fetch'
          ? error.message : 'Unable to connect to NetPulse. Please try again.');
      }
    } finally {
      if (!controller.signal.aborted) setPending(false);
    }
  }

  return (
    <dialog ref={dialogRef} className="device-dialog" aria-labelledby="add-device-title"
      onCancel={(event) => { event.preventDefault(); if (!pending) onClose(); }}>
      <div className="dialog-heading">
        <h2 id="add-device-title">Add Device</h2>
        <button type="button" className="icon-button" aria-label="Close registration form" title="Close" disabled={pending} onClick={onClose}><X size={20} aria-hidden="true" /></button>
      </div>
      <form noValidate onSubmit={(event) => void submit(event)} aria-busy={pending}>
        <fieldset disabled={pending}>
          {(['device_id', 'name', 'ip_address'] as const).map((field) => (
            <div className="form-field" key={field}>
              <label htmlFor={`add-${field}`}>{field === 'device_id' ? 'Device ID' : field === 'name' ? 'Device Name' : 'IP Address'}</label>
              <input id={`add-${field}`} required value={device[field]} autoFocus={field === 'device_id'}
                autoComplete="off" spellCheck={false} aria-invalid={Boolean(errors[field])}
                aria-describedby={errors[field] ? `${field}-error` : undefined}
                onChange={(event) => updateField(field, event.target.value)} />
              {errors[field] && <p className="field-error" id={`${field}-error`}>{errors[field]}</p>}
            </div>
          ))}
          <div className="form-grid">
            <div className="form-field">
              <label htmlFor="add-type">Device Type</label>
              <select id="add-type" value={device.device_type} onChange={(event) => updateField('device_type', event.target.value)}>
                <option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option>
              </select>
            </div>
            <div className="form-field">
              <label htmlFor="add-status">Initial Status</label>
              <select id="add-status" value={device.status} onChange={(event) => updateField('status', event.target.value)}>
                <option value="online">Online</option><option value="offline">Offline</option>
              </select>
            </div>
          </div>
        </fieldset>
        {apiError && <p className="form-error" role="alert">{apiError}</p>}
        <div className="dialog-actions">
          <button type="button" className="secondary-button" disabled={pending} onClick={onClose}>Cancel</button>
          <button type="submit" className="primary-button" disabled={pending}>
            {pending ? <LoaderCircle size={16} className="spinner" aria-hidden="true" /> : <Plus size={16} aria-hidden="true" />}
            {pending ? 'Adding Device...' : 'Add Device'}
          </button>
        </div>
      </form>
    </dialog>
  );
}