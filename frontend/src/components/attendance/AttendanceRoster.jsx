import { ATTENDANCE_STATUSES, METHOD_LABELS, STATUS_LABELS } from '../../utils/attendance'
import Avatar from '../common/Avatar'
import DataTable from '../common/DataTable'

/**
 * students: roster of the selected class.
 * marks: { [studentId]: { status, method, time } }
 * onMark(studentId, status) is called when a teacher changes a status by hand.
 */
export default function AttendanceRoster({ students, marks, canEdit, onMark }) {
  const columns = [
    {
      key: 'student',
      header: 'Student',
      render: (student) => (
        <div className="person-cell">
          <Avatar name={student.name} size={32} />
          <div>
            <p className="person-cell__name">{student.name}</p>
            <p className="person-cell__meta">{student.rollNumber}</p>
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (student) => {
        const mark = marks[student.id]
        return (
          <select
            className="input input--compact"
            aria-label={`Attendance status for ${student.name}`}
            value={mark?.status ?? ''}
            disabled={!canEdit}
            onChange={(event) => onMark(student.id, event.target.value)}
          >
            {!mark && (
              <option value="" disabled>
                Not marked
              </option>
            )}
            {ATTENDANCE_STATUSES.map((status) => (
              <option key={status} value={status}>
                {STATUS_LABELS[status]}
              </option>
            ))}
          </select>
        )
      },
    },
    {
      key: 'method',
      header: 'Method',
      render: (student) => (marks[student.id] ? METHOD_LABELS[marks[student.id].method] : '-'),
    },
    { key: 'time', header: 'Time', render: (student) => marks[student.id]?.time ?? '-' },
  ]

  return <DataTable columns={columns} rows={students} getRowKey={(student) => student.id} />
}
