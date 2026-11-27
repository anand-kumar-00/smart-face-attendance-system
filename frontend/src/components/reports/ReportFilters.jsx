import { LOW_ATTENDANCE_THRESHOLD } from '../../utils/attendance'

/** filters: { classId, subject, lowOnly }. onChange(field, value). */
export default function ReportFilters({ filters, classes, subjectOptions, onChange }) {
  return (
    <div className="toolbar">
      <select
        className="input toolbar__select"
        aria-label="Filter by class"
        value={filters.classId}
        onChange={(event) => onChange('classId', event.target.value)}
      >
        <option value="">All classes</option>
        {classes.map((classItem) => (
          <option key={classItem.id} value={classItem.id}>
            {classItem.name}
          </option>
        ))}
      </select>

      <select
        className="input toolbar__select"
        aria-label="Filter by subject"
        value={filters.subject}
        disabled={!filters.classId}
        onChange={(event) => onChange('subject', event.target.value)}
      >
        <option value="">{filters.classId ? 'All subjects' : 'Pick a class for subjects'}</option>
        {subjectOptions.map((subject) => (
          <option key={subject} value={subject}>
            {subject}
          </option>
        ))}
      </select>

      <label className="checkbox">
        <input
          type="checkbox"
          checked={filters.lowOnly}
          onChange={(event) => onChange('lowOnly', event.target.checked)}
        />
        Below {LOW_ATTENDANCE_THRESHOLD}% only
      </label>
    </div>
  )
}
