import { ScanFace } from 'lucide-react'

import SystemStatusCard from '../components/dashboard/SystemStatusCard'
import useHealthCheck from '../hooks/useHealthCheck'

export default function Dashboard() {
  const { health, isLoading, error, refresh } = useHealthCheck()

  return (
    <main className="page">
      <div className="page__inner">
        <header className="page__header">
          <div className="brand-mark"><ScanFace size={28} /></div>
          <div>
            <h1>Smart Face Attendance</h1>
            <p>
              Phase 1: project setup. This page checks that the frontend can reach the
              backend and the database.
            </p>
          </div>
        </header>

        <SystemStatusCard
          health={health}
          isLoading={isLoading}
          error={error}
          onRefresh={refresh}
        />
      </div>
    </main>
  )
}
