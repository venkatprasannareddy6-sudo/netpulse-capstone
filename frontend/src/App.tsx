import { useEffect, useState } from 'react'
import { ArrowUpRight, Boxes, ChevronDown, CircleHelp, ClipboardList, ExternalLink, Layers3, LoaderCircle, Network, RefreshCw, Server, Wifi, WifiOff } from 'lucide-react'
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

function App() {
  const [state, setState] = useState<DeviceState>({ kind: 'loading' })
  const [requestNumber, setRequestNumber] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      try {
        const response = await fetch('/api/devices', { signal: controller.signal })
        if (!response.ok) throw new Error('Could not load devices')
        const devices: Device[] = await response.json()
        if (!controller.signal.aborted) setState({ kind: 'success', devices })
      } catch {
        if (!controller.signal.aborted) setState({ kind: 'error' })
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [requestNumber])

  function refreshDevices() {
    setState({ kind: 'loading' })
    setRequestNumber((current) => current + 1)
  }

  const devices = state.kind === 'success' ? state.devices : []
  const onlineCount = devices.filter((device) => device.status === 'online').length
  const offlineCount = devices.filter((device) => device.status === 'offline').length
  const displayCount = (count: number) => state.kind === 'success' ? new Intl.NumberFormat('en-US').format(count) : '—'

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
        <header className="topbar"><div className="breadcrumbs">Workspace <span>/</span> <strong>Devices</strong></div><div className="topbar-right"><span className="live-dot" /> Network workspace <span className="top-avatar">N</span></div></header>
        <div className="content">
          <div className="page-heading"><div><div className="eyebrow"><span /> NETWORK MONITORING</div><h1>Devices</h1><p>Your network, all in one place.</p></div></div>
          <section className="overview device-overview" aria-label="Device overview">
            <div className="overview-intro"><span className="section-kicker">AT A GLANCE</span><h2>Your network,<br />in numbers<span>.</span></h2><p>An overview of your devices.</p><div className="intro-decoration"><span /><span /><span /><span /></div></div>
            <div className="metric"><div className="metric-top"><span className="metric-icon coral"><Network size={19} /></span><ArrowUpRight size={16} /></div><div className="metric-value">{displayCount(devices.length)}</div><div className="metric-name">Total Devices</div><div className="metric-note">Devices in inventory</div></div>
            <div className="metric"><div className="metric-top"><span className="metric-icon mint"><Wifi size={19} /></span><ArrowUpRight size={16} /></div><div className="metric-value">{displayCount(onlineCount)}</div><div className="metric-name">Online Devices</div><div className="metric-note">Currently online</div></div>
            <div className="metric"><div className="metric-top"><span className="metric-icon yellow"><WifiOff size={19} /></span><ArrowUpRight size={16} /></div><div className="metric-value">{displayCount(offlineCount)}</div><div className="metric-name">Offline Devices</div><div className="metric-note">Currently offline</div></div>
          </section>
          <section className="inventory-section" aria-labelledby="inventory-heading">
            <div className="section-heading"><div><div className="section-kicker">THE FULL PICTURE</div><h2 id="inventory-heading">Device inventory <span>{displayCount(devices.length)}</span></h2><p>A closer look at your network devices.</p></div><button className="icon-button refresh-button" onClick={refreshDevices} aria-label="Refresh devices" title="Refresh devices" disabled={state.kind === 'loading'}><RefreshCw size={17} className={state.kind === 'loading' ? 'spin' : ''} /></button></div>
            {state.kind === 'loading' ? <div className="empty-state" role="status"><LoaderCircle className="spin" size={26} /><p>Loading devices...</p></div> : state.kind === 'error' ? <div className="empty-state error-state" role="alert"><CircleHelp size={26} /><h3>Couldn't load your devices</h3><p>Unable to connect to the device API. Check that the server is running and try again.</p><button className="secondary-button" onClick={refreshDevices}>Try again</button></div> : devices.length === 0 ? <div className="empty-state" role="status"><ClipboardList size={27} /><h3>No devices found</h3><p>There are no devices in your inventory.</p></div> : <div className="table-scroll"><table><thead><tr><th scope="col">ID</th><th scope="col">NAME</th><th scope="col">TYPE</th><th scope="col">IP ADDRESS</th><th scope="col">STATUS</th></tr></thead><tbody>{devices.map((device, index) => <tr key={device.device_id}><td className="muted-cell">{device.device_id}</td><td><div className="product-cell"><span className={`product-icon color-${index % 4}`}><Server size={20} /></span><span className="product-copy"><strong>{device.name}</strong></span></div></td><td className="device-type">{device.device_type}</td><td className="muted-cell">{device.ip_address}</td><td><span className={`status ${device.status === 'online' ? 'status-in' : 'status-out'}`}><span />{device.status === 'online' ? 'Online' : 'Offline'}</span></td></tr>)}</tbody></table></div>}
            {state.kind === 'success' && <div className="table-footer"><span>Showing <strong>{displayCount(devices.length)}</strong> devices</span><span>NetPulse <span className="footer-star">✳</span></span></div>}
          </section>
          <footer className="page-footer"><span>NETPULSE / DEVICES</span><span>Network overview.</span></footer>
        </div>
      </main>
    </div>
  )
}

export default App