import { ATTENDANCE_STATUSES, STATUS_LABELS } from '../../utils/attendance'
import EmptyState from '../common/EmptyState'

/** summary: { present, late, absent, excused, total } */
export default function TodaySummary({ summary }) {
  if (summary.total === 0) {
    return (
      <EmptyState
        title="No sessions today"
        message="Today's summary appears after the first attendance session."
      />
    )
  }

  return (
    <ul className="summary-list">
      {ATTENDANCE_STATUSES.map((status) => {
        const count = summary[status]
        const share = (count / summary.total) * 100
        return (
          <li key={status}>
            <div className="summary-list__head">
              <span>{STATUS_LABELS[status]}</span>
              <strong>{count}</strong>
            </div>
            <div className="progress__track">
              <div
                className={`progress__fill progress__fill--status-${status}`}
                style={{ width: `${share}%` }}
              />
            </div>
          </li>
        )
      })}
    </ul>
  )
}
