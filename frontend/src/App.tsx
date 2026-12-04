import { useEffect, useState } from 'react'
import { ArrowUpRight, Boxes, ChevronDown, CircleHelp, ClipboardList, ExternalLink, Layers3, LoaderCircle, Network, Plus, RefreshCw, Search, Server, Wifi, WifiOff, X } from 'lucide-react'
import './App.css'

type Device = {
  device_id: string
  name: string
  device_type: 'router' | 'switch' | 'server'
  ip_address: string
  status: 'online' | 'offline'
}

type DeviceState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'success'; devices: Device[] }

type DeviceTypeAnalytics = {
  device_type: 'router' | 'switch' | 'server'
  total: number
  online: number
  offline: number
}

type RepeatedAlertDevice = {
  device_id: string
  name: string
  alert_count: number
}

type LatestAlert = {
  device_id: string
  name: string
  message: string
  timestamp: string
}

type DeviceAnalytics = {
  total_devices: number
  online_count: number
  offline_count: number
  by_device_type: DeviceTypeAnalytics[]
  total_alerts: number
  repeated_alert_devices: RepeatedAlertDevice[]
  latest_alerts: LatestAlert[]
}

type AnalyticsState =
  | { kind: 'loading' }
  | { kind: 'error' }
  | { kind: 'success'; data: DeviceAnalytics }

function App() {
  const [token, setToken] = useState<string | null>(null)
  const [profile, setProfile] = useState<{ username: string; role: 'admin' | 'viewer' } | null>(null)
  const [loginForm, setLoginForm] = useState({ username: '', password: '' })
  const [loginError, setLoginError] = useState('')
  const [loggingIn, setLoggingIn] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [state, setState] = useState<DeviceState>({ kind: 'loading' })
  const [fullDevices, setFullDevices] = useState<Device[]>([])
  const [analytics, setAnalytics] = useState<AnalyticsState>({ kind: 'loading' })
  const [requestNumber, setRequestNumber] = useState(0)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [typeFilter, setTypeFilter] = useState('all')
  const [modalOpen, setModalOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState('')
  const [formSuccess, setFormSuccess] = useState('')
  const [form, setForm] = useState({ name: '', device_type: 'router', ip_address: '', status: 'online' })

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setState({ kind: 'loading' })
      try {
        const params = new URLSearchParams()
        if (search.trim()) params.set('search', search.trim())
        if (statusFilter !== 'all') params.set('status', statusFilter)
        if (typeFilter !== 'all') params.set('device_type', typeFilter)

        const [allResponse, filteredResponse, analyticsResponse] = await Promise.all([
          fetch('/api/devices', { headers: { Authorization: `Bearer ${token}` }, signal: controller.signal }),
          fetch(`/api/devices${params.size ? `?${params}` : ''}`, { headers: { Authorization: `Bearer ${token}` }, signal: controller.signal }),
          fetch('/api/analytics/devices', { headers: { Authorization: `Bearer ${token}` }, signal: controller.signal }),
        ])
        if (!allResponse.ok || !filteredResponse.ok) throw new Error('Could not load devices')

        const [allDevices, filteredDevices]: [Device[], Device[]] = await Promise.all([
          allResponse.json(),
          filteredResponse.json(),
        ])
        if (analyticsResponse.ok) {
          setAnalytics({ kind: 'success', data: await analyticsResponse.json() })
        } else {
          setAnalytics({ kind: 'error' })
        }
        if (!controller.signal.aborted) {
          setFullDevices(allDevices)
          setState({ kind: 'success', devices: filteredDevices })
        }
      } catch {
        if (!controller.signal.aborted) setState({ kind: 'error' })
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [requestNumber, search, statusFilter, typeFilter, token])

  async function submitLogin(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setLoggingIn(true)
    setLoginError('')
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(loginForm),
      })
      const body = await response.json().catch(() => null)
      if (!response.ok) throw new Error('Invalid username or password')
      const nextToken = body.access_token as string
      const profileResponse = await fetch('/api/auth/me', { headers: { Authorization: `Bearer ${nextToken}` } })
      if (!profileResponse.ok) throw new Error('Could not load account')
      setProfile(await profileResponse.json())
      setToken(nextToken)
      setLoginForm({ username: '', password: '' })
    } catch (error) {
      setLoginError(error instanceof Error ? error.message : 'Could not sign in')
    } finally {
      setLoggingIn(false)
    }
  }

  function logout() {
    setToken(null)
    setProfile(null)
    setFullDevices([])
    setState({ kind: 'loading' })
  }

  function refreshDevices() {
    setRequestNumber((current) => current + 1)
  }

  function clearFilters() {
    setSearch('')
    setStatusFilter('all')
    setTypeFilter('all')
  }

  async function submitDevice(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    setFormError('')
    setFormSuccess('')

    try {
      const response = await fetch('/api/devices', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(form),
      })
      const body = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(body?.detail || 'Could not register the device')
      }
      setFormSuccess('Device registered successfully')
      setForm({ name: '', device_type: 'router', ip_address: '', status: 'online' })
      setRequestNumber((current) => current + 1)
      window.setTimeout(() => {
        setModalOpen(false)
        setFormSuccess('')
      }, 700)
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Could not register the device')
    } finally {
      setSubmitting(false)
    }
  }

  const devices = state.kind === 'success' ? state.devices : []
  const onlineCount = fullDevices.filter((device) => device.status === 'online').length
  const offlineCount = fullDevices.filter((device) => device.status === 'offline').length
  const displayCount = (count: number) => state.kind === 'success' ? new Intl.NumberFormat('en-US').format(count) : '—'

  if (!token || !profile) {
    return (
      <main className="login-page">
        <section className="login-panel" aria-labelledby="login-title">
          <div className="login-brand"><span className="brand-mark">N</span><span>netpulse.</span></div>
          <span className="eyebrow">NETWORK OPERATIONS</span>
          <h1 id="login-title">Welcome back</h1>
          <p>Sign in to monitor the NetPulse network.</p>
          <form onSubmit={submitLogin}>
            <label>Username<input autoComplete="username" required value={loginForm.username} onChange={(event) => setLoginForm({ ...loginForm, username: event.target.value })} /></label>
            <label>Password<div className="password-wrap"><input type={showPassword ? 'text' : 'password'} autoComplete="current-password" required value={loginForm.password} onChange={(event) => setLoginForm({ ...loginForm, password: event.target.value })} /><button type="button" onClick={() => setShowPassword((value) => !value)}>{showPassword ? 'Hide' : 'Show'}</button></div></label>
            {loginError && <p className="form-error" role="alert">{loginError}</p>}
            <button className="primary-button login-submit" type="submit" disabled={loggingIn}>{loggingIn ? 'Signing in...' : 'Sign in'}</button>
          </form>
        </section>
      </main>
    )
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#devices" aria-label="NetPulse home"><span className="brand-mark"><Layers3 size={21} strokeWidth={2.2} /></span><span>netpulse<span className="brand-period">.</span></span></a>
        <div className="workspace-label">WORKSPACE</div>
        <div className="workspace-switch"><span className="workspace-icon">N</span><span className="workspace-name"><strong>My workspace</strong><small>Network monitoring</small></span><ChevronDown size={15} /></div>
        <div className="nav-label">MANAGE</div>
        <nav className="nav" aria-label="Main navigation"><a className="nav-active" href="#devices"><Boxes size={18} /> Devices <span>{displayCount(devices.length)}</span></a></nav>
        <div className="sidebar-bottom"><a className="help-link" href="http://127.0.0.1:8000/docs" target="_blank" rel="noreferrer"><CircleHelp size={18} /> API documentation <ExternalLink size={14} /></a><div className="sidebar-profile"><span className="profile-avatar">N</span><span><strong>NetPulse</strong><small>Your workspace</small></span></div></div>
      </aside>
      <main className="main" id="devices">
        <header className="topbar"><div className="breadcrumbs">Workspace <span>/</span> <strong>Devices</strong></div><div className="topbar-right"><span className="live-dot" /> {profile.username} / {profile.role}<button className="logout-button" type="button" onClick={logout}>Logout</button><span className="top-avatar">N</span></div></header>
        <div className="content">
          <div className="page-heading"><div><div className="eyebrow"><span /> NETWORK MONITORING</div><h1>Devices</h1><p>Your network, all in one place.</p></div>{profile.role === 'admin' && <button className="primary-button" type="button" onClick={() => { setFormError(''); setModalOpen(true) }}><Plus size={16} /> Add Device</button>}</div>
          <section className="overview device-overview" aria-label="Device overview">
            <div className="overview-intro"><span className="section-kicker">AT A GLANCE</span><h2>Your network,<br />in numbers<span>.</span></h2><p>An overview of your devices.</p><div className="intro-decoration"><span /><span /><span /><span /></div></div>
            <div className="metric"><div className="metric-top"><span className="metric-icon coral"><Network size={19} /></span><ArrowUpRight size={16} /></div><div className="metric-value">{displayCount(fullDevices.length)}</div><div className="metric-name">Total Devices</div><div className="metric-note">Devices in inventory</div></div>
            <div className="metric"><div className="metric-top"><span className="metric-icon mint"><Wifi size={19} /></span><ArrowUpRight size={16} /></div><div className="metric-value">{displayCount(onlineCount)}</div><div className="metric-name">Online Devices</div><div className="metric-note">Currently online</div></div>
            <div className="metric"><div className="metric-top"><span className="metric-icon yellow"><WifiOff size={19} /></span><ArrowUpRight size={16} /></div><div className="metric-value">{displayCount(offlineCount)}</div><div className="metric-name">Offline Devices</div><div className="metric-note">Currently offline</div></div>
          </section>
          <section className="analytics-section" aria-labelledby="analytics-heading">
            <div className="section-heading"><div><div className="section-kicker">NETWORK HEALTH</div><h2 id="analytics-heading">Device Analytics</h2><p>Live distribution and alert insights.</p></div></div>
            {analytics.kind === 'loading' ? <div className="analytics-loading" role="status"><LoaderCircle className="spin" size={22} /> Loading analytics...</div> : analytics.kind === 'error' ? <div className="empty-state error-state" role="alert"><CircleHelp size={24} /><h3>Couldn't load analytics</h3></div> : <div className="analytics-grid">
              <div className="analytics-panel distribution-panel">
                <h3>Device distribution</h3>
                {analytics.data.by_device_type.map((row) => {
                  const onlinePercent = row.total ? (row.online / row.total) * 100 : 0
                  const offlinePercent = row.total ? (row.offline / row.total) * 100 : 0
                  return <div className="distribution-row" key={row.device_type}><div className="distribution-label"><strong>{row.device_type}</strong><span>{row.total} total</span></div><div className="stacked-bar" aria-label={`${row.device_type}: ${row.online} online, ${row.offline} offline`}><span className="bar-online" style={{ width: `${onlinePercent}%` }} /><span className="bar-offline" style={{ width: `${offlinePercent}%` }} /></div><div className="distribution-counts"><span>{row.online} online</span><span>{row.offline} offline</span></div></div>
                })}
              </div>
              <div className="analytics-panel alerts-panel">
                <div className="alerts-summary"><div><span className="section-kicker">TOTAL ALERTS</span><strong>{analytics.data.total_alerts}</strong></div><div><span className="section-kicker">REPEAT DEVICES</span><strong>{analytics.data.repeated_alert_devices.length}</strong></div></div>
                <h3>Repeated alerts</h3>
                {analytics.data.repeated_alert_devices.length === 0 ? <p className="analytics-empty">No repeated-alert devices.</p> : <div className="repeat-list">{analytics.data.repeated_alert_devices.map((alert) => <div className="repeat-row" key={alert.device_id}><span><strong>{alert.name}</strong><small>{alert.device_id}</small></span><b>{alert.alert_count}</b></div>)}</div>}
              </div>
              <div className="analytics-panel latest-panel">
                <h3>Latest alerts</h3>
                {analytics.data.latest_alerts.length === 0 ? <p className="analytics-empty">No alert records yet.</p> : <div className="latest-list">{analytics.data.latest_alerts.slice(0, 4).map((alert, index) => <article className="latest-alert" key={`${alert.device_id}-${alert.timestamp}-${index}`}><span className="alert-dot" /><div><strong>{alert.name}</strong><p>{alert.message}</p><time dateTime={alert.timestamp}>{new Date(alert.timestamp).toLocaleString()}</time></div></article>)}</div>}
              </div>
            </div>}
          </section>
          <section className="inventory-section" aria-labelledby="inventory-heading">
            <div className="section-heading"><div><div className="section-kicker">THE FULL PICTURE</div><h2 id="inventory-heading">Device inventory <span>{displayCount(devices.length)}</span></h2><p>A closer look at your network devices.</p></div><button className="icon-button refresh-button" onClick={refreshDevices} aria-label="Refresh devices" title="Refresh devices" disabled={state.kind === 'loading'}><RefreshCw size={17} className={state.kind === 'loading' ? 'spin' : ''} /></button></div>
            <div className="table-toolbar">
              <label className="search-wrap"><Search size={16} /><span className="sr-only">Search devices</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search by name, IP or ID" /></label>
              <div className="filter-controls">
                <label>Status <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="all">All</option><option value="online">Online</option><option value="offline">Offline</option></select></label>
                <label>Type <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)}><option value="all">All</option><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label>
                {(search || statusFilter !== 'all' || typeFilter !== 'all') && <button className="clear-filter" type="button" onClick={clearFilters}>Clear Filters</button>}
              </div>
            </div>
            {state.kind === 'loading' ? <div className="empty-state" role="status"><LoaderCircle className="spin" size={26} /><p>Loading devices...</p></div> : state.kind === 'error' ? <div className="empty-state error-state" role="alert"><CircleHelp size={26} /><h3>Couldn't load your devices</h3><p>Unable to connect to the device API. Check that the server is running and try again.</p><button className="secondary-button" onClick={refreshDevices}>Try again</button></div> : devices.length === 0 ? <div className="empty-state" role="status"><ClipboardList size={27} /><h3>No devices found</h3><p>There are no devices in your inventory.</p></div> : <div className="table-scroll"><table><thead><tr><th scope="col">ID</th><th scope="col">NAME</th><th scope="col">TYPE</th><th scope="col">IP ADDRESS</th><th scope="col">STATUS</th></tr></thead><tbody>{devices.map((device, index) => <tr key={device.device_id}><td className="muted-cell">{device.device_id}</td><td><div className="product-cell"><span className={`product-icon color-${index % 4}`}><Server size={20} /></span><span className="product-copy"><strong>{device.name}</strong></span></div></td><td className="device-type">{device.device_type}</td><td className="muted-cell">{device.ip_address}</td><td><span className={`status ${device.status === 'online' ? 'status-in' : 'status-out'}`}><span />{device.status === 'online' ? 'Online' : 'Offline'}</span></td></tr>)}</tbody></table></div>}
            {state.kind === 'success' && <div className="table-footer"><span>Showing <strong>{displayCount(devices.length)}</strong> devices</span><span>NetPulse <span className="footer-star">✳</span></span></div>}
          </section>
          <footer className="page-footer"><span>NETPULSE / DEVICES</span><span>Network overview.</span></footer>
        </div>
      </main>
      {modalOpen && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setModalOpen(false) }}><div className="modal" role="dialog" aria-modal="true" aria-labelledby="add-device-title"><div className="modal-heading"><div><div className="modal-icon"><Server size={20} /></div><h2 id="add-device-title">Add Device<span>.</span></h2></div><button className="icon-button" type="button" onClick={() => setModalOpen(false)} aria-label="Close add device form"><X size={18} /></button></div><p className="modal-description">Register a network device in your inventory.</p><form onSubmit={submitDevice}><label>Name<input required minLength={1} maxLength={100} value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="Chennai-Edge-Router" /></label><div className="form-row"><label>Device type<select value={form.device_type} onChange={(event) => setForm({ ...form, device_type: event.target.value })}><option value="router">Router</option><option value="switch">Switch</option><option value="server">Server</option></select></label><label>Status<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}><option value="online">Online</option><option value="offline">Offline</option></select></label></div><label>IP address<input required value={form.ip_address} onChange={(event) => setForm({ ...form, ip_address: event.target.value })} placeholder="192.168.80.10" /></label>{formError && <p className="form-error" role="alert">{formError}</p>}{formSuccess && <p className="form-success" role="status">{formSuccess}</p>}<div className="modal-actions"><button className="secondary-button" type="button" onClick={() => setModalOpen(false)}>Cancel</button><button className="primary-button" type="submit" disabled={submitting}>{submitting ? 'Adding...' : 'Add Device'}</button></div></form></div></div>}
    </div>
  )
}

export default App