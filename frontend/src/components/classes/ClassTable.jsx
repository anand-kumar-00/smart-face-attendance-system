import { BookOpen, Pencil, Trash2 } from 'lucide-react'

import DataTable from '../common/DataTable'
import EmptyState from '../common/EmptyState'

export default function ClassTable({
  classes,
  teacherNameById,
  studentCountByClass,
  onEdit,
  onDelete,
}) {
  const columns = [
    {
      key: 'name',
      header: 'Class',
      render: (classItem) => <strong>{classItem.name}</strong>,
    },
    {
      key: 'teacher',
      header: 'Teacher',
      render: (classItem) => classItem.teacherName?.trim() || teacherNameById.get(classItem.teacherId) || 'Unassigned',
    },
    {
      key: 'subjects',
      header: 'Subjects',
      render: (classItem) => (
        <ul className="tag-list">
          {classItem.subjects.map((subject) => (
            <li key={subject} className="tag">
              {subject}
            </li>
          ))}
        </ul>
      ),
    },
    {
      key: 'students',
      header: 'Students',
      render: (classItem) => studentCountByClass.get(classItem.id) ?? 0,
    },
    {
      key: 'schedule',
      header: 'Weekly schedule',
      render: (classItem) =>
        classItem.schedule.length === 0 ? (
          '-'
        ) : (
          <ul className="schedule-list">
            {classItem.schedule.map((slot) => (
              <li key={`${slot.day}-${slot.start}-${slot.subject}`}>
                {slot.day} {slot.start}-{slot.end} · {slot.subject}
              </li>
            ))}
          </ul>
        ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'table__actions',
      render: (classItem) => (
        <>
          <button
            type="button"
            className="icon-button"
            aria-label={`Edit ${classItem.name}`}
            onClick={() => onEdit(classItem)}
          >
            <Pencil size={17} />
          </button>
          <button
            type="button"
            className="icon-button icon-button--danger"
            aria-label={`Delete ${classItem.name}`}
            onClick={() => onDelete(classItem)}
          >
            <Trash2 size={17} />
          </button>
        </>
      ),
    },
  ]

  return (
    <DataTable
      columns={columns}
      rows={classes}
      getRowKey={(classItem) => classItem.id}
      emptyState={
        <EmptyState
          icon={BookOpen}
          title="No classes yet"
          message="Create a class before adding students or starting attendance."
        />
      }
    />
  )
}
