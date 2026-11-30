import { ArrowLeft, BookOpen, TrendingUp, UserCheck, UserX, Users } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'

import Avatar from '../components/common/Avatar'
import DataTable from '../components/common/DataTable'
import EmptyState from '../components/common/EmptyState'
import ProgressBar from '../components/common/ProgressBar'
import StatusBadge from '../components/common/StatusBadge'
import StatCard from '../components/dashboard/StatCard'
import useAttendanceData from '../hooks/useAttendanceData'
import { calculatePercentage, summarizeStudent } from '../utils/attendance'
import { formatDate } from '../utils/format'

export default function StudentProfile() {
  const { studentId } = useParams()
  const { students, classes } = useAttendanceData()

  const student = students.find((item) => item.id === studentId)

  if (!student) {
    return (
      <section className="card">
        <EmptyState
          icon={Users}
          title="Student not found"
          message="This student may have been removed."
          action={
            <Link to="/students" className="button button--primary">
              Back to students
            </Link>
          }
        />
      </section>
    )
  }

  const className = classes.find((item) => item.id === student.classId)?.name ?? 'Unassigned'
  const totals = summarizeStudent(student)
  const subjectRows = Object.entries(student.attendance).map(([subject, entry]) => ({
    subject,
    ...entry,
    missed: entry.conducted - entry.attended,
    percentage: calculatePercentage(entry.attended, entry.conducted),
  }))

  const columns = [
    { key: 'subject', header: 'Subject' },
    { key: 'conducted', header: 'Conducted' },
    { key: 'attended', header: 'Attended' },
    { key: 'missed', header: 'Missed' },
    {
      key: 'percentage',
      header: 'Attendance',
      render: (row) => <ProgressBar value={row.percentage} />,
    },
  ]

  return (
    <>
      <Link to="/students" className="back-link">
        <ArrowLeft size={16} /> Back to students
      </Link>

      <section className="card profile">
        <Avatar name={student.name} size={72} />
        <div className="profile__body">
          <h1 className="profile__name">{student.name}</h1>
          <p className="profile__code">{student.studentCode}</p>
          <dl className="profile__details">
            <div>
              <dt>Email</dt>
              <dd>{student.email}</dd>
            </div>
            <div>
              <dt>Class</dt>
              <dd>{className}</dd>
            </div>
            <div>
              <dt>Roll number</dt>
              <dd>{student.rollNumber}</dd>
            </div>
            <div>
              <dt>Registered on</dt>
              <dd>{formatDate(student.registeredOn)}</dd>
            </div>
            <div>
              <dt>Face recognition</dt>
              <dd>
                <StatusBadge variant={student.faceRegistered ? 'success' : 'warning'}>
                  {student.faceRegistered ? 'Registered' : 'Not registered'}
                </StatusBadge>
              </dd>
            </div>
          </dl>
        </div>
      </section>

      <div className="grid-stats">
        <StatCard icon={BookOpen} label="Lectures conducted" value={totals.conducted} tone="navy" />
        <StatCard icon={UserCheck} label="Lectures attended" value={totals.attended} tone="green" />
        <StatCard icon={UserX} label="Lectures missed" value={totals.missed} tone="red" />
        <StatCard icon={TrendingUp} label="Attendance" value={`${totals.percentage}%`} tone="amber" />
      </div>

      <section className="card">
        <div className="card__header">
          <h2>Subject-wise attendance</h2>
        </div>
        <DataTable
          columns={columns}
          rows={subjectRows}
          getRowKey={(row) => row.subject}
          emptyState={
            <EmptyState
              title="No attendance recorded yet"
              message="Attendance appears here after this student's class has had a session."
            />
          }
        />
      </section>
    </>
  )
}
