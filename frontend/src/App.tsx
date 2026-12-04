import { useEffect, useState } from 'react';
import { Activity, CircleCheck, CircleAlert, Network, Router, Server, Workflow, Plus, Search, X } from 'lucide-react';
import { AddDeviceDialog } from './AddDeviceDialog';
import { AnalyticsPanel } from './AnalyticsPanel';
import { getDevices, updateDeviceStatus } from './api/devices';
import type { Device } from './api/devices';
import { useAuth } from './AuthContext';
import { LoginPage } from './LoginPage';

type InventoryState =
  | { status: 'loading' }
  | { status: 'ready'; devices: Device[] }
  | { status: 'error' };

const typeIcons = { router: Router, switch: Workflow, server: Server };

export function App() {
  const { user } = useAuth();
  return user ? <Dashboard /> : <LoginPage />;
}

function Dashboard() {
  const { user, logout, apiFetch } = useAuth();
  const [inventory, setInventory] = useState<InventoryState>({ status: 'loading' });
  const [fullInventory, setFullInventory] = useState<InventoryState>({ status: 'loading' });
  const [registrationOpen, setRegistrationOpen] = useState(false);
  const [revision, setRevision] = useState(0);
  const [notice, setNotice] = useState('');
  const [statusError, setStatusError] = useState('');
  const [pendingDevice, setPendingDevice] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState<Device['status'] | ''>('');
  const [typeFilter, setTypeFilter] = useState<Device['device_type'] | ''>('');

  useEffect(() => {
    const timeout = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timeout);
  }, [search]);

  useEffect(() => {
    const controller = new AbortController();
    setFullInventory({ status: 'loading' });
    async function loadInventory() {
      try {
        const data = await getDevices(apiFetch, controller.signal);
        if (!controller.signal.aborted) setFullInventory({ status: 'ready', devices: data });
      } catch {
        if (!controller.signal.aborted) setFullInventory({ status: 'error' });
      }
    }
    void loadInventory();
    return () => controller.abort();
  }, [revision, apiFetch]);

  useEffect(() => {
    const controller = new AbortController();
    setInventory({ status: 'loading' });
    async function loadFilteredInventory() {
      try {
        const data = await getDevices(apiFetch, controller.signal, {
          search: debouncedSearch,
          status: statusFilter,
          device_type: typeFilter,
        });
        if (!controller.signal.aborted) setInventory({ status: 'ready', devices: data });
      } catch {
        if (!controller.signal.aborted) setInventory({ status: 'error' });
      }
    }
    void loadFilteredInventory();
    return () => controller.abort();
  }, [debouncedSearch, statusFilter, typeFilter, revision, apiFetch]);

  async function changeStatus(device: Device) {
    setPendingDevice(device.device_id);
    setStatusError('');
    try {
      await updateDeviceStatus(apiFetch, device);
      setRevision((current) => current + 1);
    } catch (error) {
      setStatusError(error instanceof Error ? error.message : 'Unable to update device status.');
    } finally {
      setPendingDevice(null);
    }
  }

  const devices = inventory.status === 'ready' ? inventory.devices : [];
  const allDevices = fullInventory.status === 'ready' ? fullInventory.devices : [];
  const online = allDevices.filter((device) => device.status === 'online').length;
  const offline = allDevices.filter((device) => device.status === 'offline').length;
  const filtersActive = Boolean(search.trim() || statusFilter || typeFilter);
  const metrics = [
    { label: 'Total Devices', count: allDevices.length, Icon: Network, tone: 'total' },
    { label: 'Online Devices', count: online, Icon: CircleCheck, tone: 'online' },
    { label: 'Offline Devices', count: offline, Icon: CircleAlert, tone: 'offline' },
  ];

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="header-inner">
          <div className="brand"><Activity aria-hidden="true" /><span>NetPulse</span></div>
          <div className="account-info"><span>{user?.username} · {user?.role}</span><button type="button" className="secondary-button" onClick={logout}>Logout</button></div>
        </div>
      </header>
      <main aria-busy={inventory.status === 'loading'}>
        <div className="page-heading">
          <div><p className="eyebrow">NETWORK / INVENTORY</p><h1>Device Overview</h1></div>
          {user?.role === 'admin' && <button type="button" className="primary-button" onClick={() => setRegistrationOpen(true)}><Plus size={16} aria-hidden="true" />Add Device</button>}
        </div>
        {notice && <p className="success-notice" role="status"><CircleCheck size={17} aria-hidden="true" />{notice}</p>}
        {statusError && <p className="form-error" role="alert">{statusError}</p>}
        <section className="metrics" aria-label="Device summary">
          {metrics.map(({ label, count, Icon, tone }) => (
            <article className={`metric ${tone}`} key={label}>
              <div className="metric-label"><h2>{label}</h2><Icon size={20} aria-hidden="true" /></div>
              <p className="metric-count">{fullInventory.status === 'ready' ? count : '--'}</p>
            </article>
          ))}
        </section>
        {fullInventory.status === 'error' && <p className="form-error" role="alert">Full inventory counts are unavailable.</p>}
        <AnalyticsPanel revision={revision} />
        <section className="inventory" aria-labelledby="inventory-title">
          <div className="inventory-heading">
            <h2 id="inventory-title">Device Inventory</h2>
            {inventory.status === 'ready' && <span>{devices.length} {filtersActive ? 'matching devices' : 'devices'}</span>}
          </div>
          <div className="inventory-toolbar">
            <div className="search-field">
              <label className="sr-only" htmlFor="device-search">Search devices</label>
              <Search size={17} aria-hidden="true" />
              <input id="device-search" type="search" placeholder="Search devices" value={search} onChange={(event) => setSearch(event.target.value)} />
            </div>
            <div className="filter-field">
              <label htmlFor="status-filter">Status</label>
              <select id="status-filter" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as Device['status'] | '')}>
                <option value="">All</option><option value="online">Online</option><option value="offline">Offline</option>
              </select>
            </div>
            <div className="filter-field">
              <label htmlFor="type-filter">Device Type</label>
              <select id="type-filter" value={typeFilter} onChange={(event) => setTypeFilter(event.target.value as Device['device_type'] | '')}>
                <option value="">All</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option>
              </select>
            </div>
            <button type="button" className="secondary-button clear-filters" disabled={!filtersActive} onClick={() => {
              setSearch(''); setDebouncedSearch(''); setStatusFilter(''); setTypeFilter('');
            }}><X size={16} aria-hidden="true" />Clear Filters</button>
          </div>
          {inventory.status === 'loading' && <p className="state-message" role="status">Loading device inventory...</p>}
          {inventory.status === 'error' && (
            <p className="state-message error" role="alert">Device inventory is unavailable. Please try again later.</p>
          )}
          {inventory.status === 'ready' && devices.length === 0 && (
            <p className="state-message" role="status">{filtersActive ? 'No devices match these filters.' : 'No devices found.'}</p>
          )}
          {inventory.status === 'ready' && devices.length > 0 && (
            <div className="table-scroll" tabIndex={0} role="region" aria-label="Device inventory table">
              <table>
                <caption className="sr-only">Registered devices and their current status</caption>
                <thead><tr><th scope="col">Device ID</th><th scope="col">Name</th><th scope="col">Type</th><th scope="col">IP Address</th><th scope="col">Status</th>{user?.role === 'admin' && <th scope="col">Action</th>}</tr></thead>
                <tbody>
                  {devices.map((device) => {
                    const TypeIcon = typeIcons[device.device_type];
                    return (
                      <tr key={device.device_id}>
                        <th scope="row" className="device-id">{device.device_id}</th>
                        <td className="device-name">{device.name}</td>
                        <td><span className="device-type"><TypeIcon size={16} aria-hidden="true" />{device.device_type}</span></td>
                        <td className="ip-address">{device.ip_address}</td>
                        <td><span className={`status ${device.status}`}><span className="status-dot" aria-hidden="true" />{device.status}</span></td>
                        {user?.role === 'admin' && <td><button className="secondary-button" type="button" disabled={pendingDevice !== null} onClick={() => void changeStatus(device)}>Set {device.status === 'online' ? 'offline' : 'online'}</button></td>}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>
      {registrationOpen && <AddDeviceDialog onClose={() => setRegistrationOpen(false)} onRegistered={(device) => {
        setRegistrationOpen(false);
        setNotice(`${device.name} was registered successfully.`);
        setRevision((current) => current + 1);
      }} />}
      <footer>NetPulse<span>Device Inventory</span></footer>
    </div>
  );
}