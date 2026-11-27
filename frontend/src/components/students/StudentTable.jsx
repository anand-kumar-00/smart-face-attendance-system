import { Pencil, ScanFace, Trash2, Users } from 'lucide-react'
import { Link } from 'react-router-dom'

import { formatDate } from '../../utils/format'
import Avatar from '../common/Avatar'
import DataTable from '../common/DataTable'
import EmptyState from '../common/EmptyState'
import StatusBadge from '../common/StatusBadge'

export default function StudentTable({ students, classNameById, onEdit, onRegisterFace, onDelete }) {
  const columns = [
    {
      key: 'student',
      header: 'Student',
      render: (student) => (
        <div className="person-cell">
          <Avatar name={student.name} />
          <div>
            <p className="person-cell__name">
              <Link to={`/students/${student.id}`}>{student.name}</Link>
            </p>
            <p className="person-cell__meta">{student.email}</p>
          </div>
        </div>
      ),
    },
    { key: 'studentCode', header: 'Student ID' },
    {
      key: 'class',
      header: 'Class',
      render: (student) => classNameById.get(student.classId) ?? 'Unassigned',
    },
    { key: 'rollNumber', header: 'Roll no.' },
    {
      key: 'registeredOn',
      header: 'Registered',
      render: (student) => formatDate(student.registeredOn),
    },
    {
      key: 'face',
      header: 'Face data',
      render: (student) => (
        <StatusBadge variant={student.faceRegistered ? 'success' : 'warning'}>
          {student.faceRegistered ? 'Registered' : 'Not registered'}
        </StatusBadge>
      ),
    },
    {
      key: 'actions',
      header: <span className="sr-only">Actions</span>,
      className: 'table__actions',
      render: (student) => (
        <>
          <button
            type="button"
            className="icon-button"
            aria-label={`Register face for ${student.name}`}
            onClick={() => onRegisterFace(student)}
          >
            <ScanFace size={17} />
          </button>
          <button
            type="button"
            className="icon-button"
            aria-label={`Edit ${student.name}`}
            onClick={() => onEdit(student)}
          >
            <Pencil size={17} />
          </button>
          <button
            type="button"
            className="icon-button icon-button--danger"
            aria-label={`Delete ${student.name}`}
            onClick={() => onDelete(student)}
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
      rows={students}
      getRowKey={(student) => student.id}
      emptyState={
        <EmptyState
          icon={Users}
          title="No students found"
          message="Try a different search or class filter, or add a new student."
        />
      }
    />
  )
}
