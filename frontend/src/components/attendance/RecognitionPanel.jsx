import { ScanFace } from 'lucide-react'

import Avatar from '../common/Avatar'
import EmptyState from '../common/EmptyState'
import StatusBadge from '../common/StatusBadge'

/**
 * recognizedStudents: [{ id, name, confidence }] with confidence from 0 to 1.
 */
export default function RecognitionPanel({ recognizedStudents = [], unknownFaceCount = 0 }) {
  return (
    <div className="stack stack--tight">
      <div className="metric-row">
        <span>Unknown faces detected</span>
        <strong>{unknownFaceCount}</strong>
      </div>

      {recognizedStudents.length === 0 ? (
        <EmptyState
          icon={ScanFace}
          title="No registered students recognised yet"
          message="Face matches are suggestions only. Confirm every attendance mark in the roster."
        />
      ) : (
        <ul className="recognition-list">
          {recognizedStudents.map((student) => (
            <li key={student.id}>
              <Avatar name={student.name} size={32} />
              <span>{student.name}</span>
              <StatusBadge variant="success">{Math.round(student.confidence * 100)}%</StatusBadge>
            </li>
          ))}
        </ul>
      )}
      {recognizedStudents.length > 0 && (
        <p className="form-field__hint" role="status">
          These matches are uncalibrated suggestions, not attendance marks. Confirm each student in the roster.
        </p>
      )}
    </div>
  )
}
