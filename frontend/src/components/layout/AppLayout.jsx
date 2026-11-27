import { Info } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import Sidebar from './Sidebar'
import Topbar from './Topbar'

export default function AppLayout() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(false)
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
          <div className="demo-banner" role="note">
            <Info size={16} />
            <span>
              Phase 2 preview: pages show sample data that resets when you refresh. Real data
              arrives in Phases 4 to 8.
            </span>
          </div>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
