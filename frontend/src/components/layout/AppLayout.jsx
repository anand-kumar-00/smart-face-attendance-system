import { useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import Sidebar from './Sidebar'
import Topbar from './Topbar'
import useAttendanceData from '../../hooks/useAttendanceData'

export default function AppLayout() {
  const { isLoading, error, refresh } = useAttendanceData()
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
  const [migrationNotice, setMigrationNotice] = useState(() => window.localStorage.getItem('attendanceMigrationNotice') || '')
  const location = useLocation()

  // Close the mobile menu after navigating
  useEffect(() => {
    setIsSidebarOpen(false)
  }, [location.pathname])

  return (
    <div className="app-shell">
      <Sidebar isOpen={isSidebarOpen} onClose={() => setIsSidebarOpen(false)} />
      <div className="app-shell__main">
        <Topbar onMenuClick={() => setIsSidebarOpen(true)} />
        <main className="app-shell__content">
          {isLoading && <div className="data-status" role="status">Loading attendance data…</div>}
          {error && (
            <div className="data-status data-status--error" role="alert">
              <span>{error}</span>
              <button type="button" className="button button--secondary" onClick={refresh}>Retry</button>
            </div>
          )}
          {migrationNotice && (
            <div className="data-status" role="status">
              <span>{migrationNotice}</span>
              <button type="button" className="button button--secondary" onClick={() => { window.localStorage.removeItem('attendanceMigrationNotice'); setMigrationNotice('') }}>Dismiss</button>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  )
}
