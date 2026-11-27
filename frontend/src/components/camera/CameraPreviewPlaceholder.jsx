import { VideoOff } from 'lucide-react'

import StatusBadge from '../common/StatusBadge'

const STATUS_TEXT = {
  idle: 'Waiting for a session',
  running: 'Session running',
  paused: 'Session paused',
  stopped: 'Session finished',
}

/** Placeholder until the real camera component is built in Phase 5. */
export default function CameraPreviewPlaceholder({ status }) {
  return (
    <div className="camera-placeholder">
      <VideoOff size={36} />
      <h3>Camera not connected yet</h3>
      <p>The live camera preview is built in Phase 5 and face recognition in Phase 6.</p>
      <StatusBadge variant="neutral">{STATUS_TEXT[status]}</StatusBadge>
    </div>
  )
}
