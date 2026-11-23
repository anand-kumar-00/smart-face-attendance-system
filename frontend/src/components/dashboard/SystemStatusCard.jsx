import { Database, RefreshCw, Server } from 'lucide-react'

import StatusBadge from '../common/StatusBadge'

function formatTimestamp(isoString) {
  return new Date(isoString).toLocaleString()
}

export default function SystemStatusCard({ health, isLoading, error, onRefresh }) {
  const isDatabaseConnected = health?.database === 'connected'

  return (
    <section className="card" aria-live="polite">
      <div className="card__header">
        <h2>System status</h2>
        <button
          type="button"
          className="button button--secondary"
          onClick={onRefresh}
          disabled={isLoading}
        >
          <RefreshCw size={16} className={isLoading ? 'icon-spin' : ''} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="state" role="alert">
          <StatusBadge variant="danger">Backend unreachable</StatusBadge>
          <p>{error}</p>
          <p className="state__hint">
            Make sure the backend is running on port 8000, then press Refresh.
          </p>
        </div>
      )}

      {!error && !health && (
        <div className="state">
          <span className="spinner" aria-hidden="true" />
          <p className="state__hint">Checking the backend…</p>
        </div>
      )}

      {!error && health && (
        <ul className="status-list">
          <li className="status-list__row">
            <span className="status-list__label"><Server size={18} /> Backend API</span>
            <StatusBadge variant="success">Online</StatusBadge>
          </li>
          <li className="status-list__row">
            <span className="status-list__label"><Database size={18} /> Database</span>
            <StatusBadge variant={isDatabaseConnected ? 'success' : 'warning'}>
              {isDatabaseConnected ? 'Connected' : 'Disconnected'}
            </StatusBadge>
          </li>
          <li className="status-list__row">
            <span className="status-list__label">Environment</span>
            <span className="status-list__value">{health.environment}</span>
          </li>
          <li className="status-list__row">
            <span className="status-list__label">Version</span>
            <span className="status-list__value">{health.version}</span>
          </li>
          <li className="status-list__row">
            <span className="status-list__label">Last checked</span>
            <span className="status-list__value">{formatTimestamp(health.timestamp)}</span>
          </li>
        </ul>
      )}
    </section>
  )
}
