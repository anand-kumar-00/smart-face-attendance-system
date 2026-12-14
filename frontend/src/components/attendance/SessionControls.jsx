import { Pause, Play, Square } from 'lucide-react'

import StatusBadge from '../common/StatusBadge'

const STATUS_BADGES = {
  idle: ['neutral', 'Not started'],
  running: ['success', 'Running'],
  paused: ['warning', 'Paused'],
  stopped: ['neutral', 'Stopped'],
}

/** status: 'idle' | 'running' | 'paused' | 'stopped' */
export default function SessionControls({ status, canStart, canResume = true, onStart, onPause, onResume, onStop }) {
  const [badgeVariant, badgeLabel] = STATUS_BADGES[status]
  const isActive = status === 'running' || status === 'paused'

  return (
    <div className="session-controls">
      <StatusBadge variant={badgeVariant}>{badgeLabel}</StatusBadge>

      <div className="session-controls__buttons">
        {!isActive && (
          <button type="button" className="button button--primary" disabled={!canStart} onClick={onStart}>
            <Play size={16} />
            {status === 'stopped' ? 'Start new session' : 'Start session'}
          </button>
        )}
        {status === 'running' && (
          <button type="button" className="button button--secondary" onClick={onPause}>
            <Pause size={16} /> Pause
          </button>
        )}
        {status === 'paused' && (
          <button type="button" className="button button--primary" disabled={!canResume} onClick={onResume}>
            <Play size={16} /> Resume
          </button>
        )}
        {isActive && (
          <button type="button" className="button button--danger" onClick={onStop}>
            <Square size={16} /> Stop
          </button>
        )}
      </div>
    </div>
  )
}
