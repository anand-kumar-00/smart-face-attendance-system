import { Download, TrendingUp, UserX, Users } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'

import DataTable from '../components/common/DataTable'
import EmptyState from '../components/common/EmptyState'
import ProgressBar from '../components/common/ProgressBar'
import StatCard from '../components/dashboard/StatCard'
import PageHeader from '../components/layout/PageHeader'
import ReportFilters from '../components/reports/ReportFilters'
import useDemoData from '../hooks/useDemoData'
import useToast from '../hooks/useToast'
import { LOW_ATTENDANCE_THRESHOLD, calculatePercentage, summarizeStudent } from '../utils/attendance'
import { downloadCsv, toCsv } from '../utils/csv'
import { toLocalISODate } from '../utils/format'

const CSV_HEADERS = [
  'Student ID',
  'Name',
  'Class',
  'Roll number',
  'Lectures conducted',
  'Lectures attended',
  'Lectures missed',
  'Attendance %',
]

const isLowAttendance = (row) => row.conducted > 0 && row.percentage < LOW_ATTENDANCE_THRESHOLD

export default function Reports() {
  const { students, classes } = useDemoData()
  const toast = useToast()
  const [filters, setFilters] = useState({ classId: '', subject: '', lowOnly: false })

  const selectedClass = classes.find((classItem) => classItem.id === filters.classId)
  const classNameById = useMemo(
    () => new Map(classes.map((classItem) => [classItem.id, classItem.name])),
    [classes],
  )

  const handleFilterChange = (field, value) => {
    setFilters((current) =>
      field === 'classId' ? { ...current, classId: value, subject: '' } : { ...current, [field]: value },
    )
  }

  const allRows = useMemo(
    () =>
      students
        .filter((student) => !filters.classId || student.classId === filters.classId)
        .map((student) => ({
          student,
          className: classNameById.get(student.classId) ?? 'Unassigned',
          ...summarizeStudent(student, filters.subject),
        })),
    [students, filters.classId, filters.subject, classNameById],
  )

  const rows = useMemo(
    () => (filters.lowOnly ? allRows.filter(isLowAttendance) : allRows),
    [allRows, filters.lowOnly],
  )

  const summary = useMemo(() => {
    const conducted = allRows.reduce((sum, row) => sum + row.conducted, 0)
    const attended = allRows.reduce((sum, row) => sum + row.attended, 0)
    return {
      average: calculatePercentage(attended, conducted),
      lowCount: allRows.filter(isLowAttendance).length,
    }
  }, [allRows])

  const handleExport = () => {
    if (rows.length === 0) {
      toast.error('There is nothing to export for these filters')
      return
    }
    const csvRows = rows.map((row) => [
      row.student.studentCode,
      row.student.name,
      row.className,
      row.student.rollNumber,
      row.conducted,
      row.attended,
      row.missed,
      row.percentage,
    ])
    downloadCsv(`attendance-report-${toLocalISODate()}.csv`, toCsv(CSV_HEADERS, csvRows))
    toast.success(`Exported ${rows.length} row(s) to CSV`)
  }

  const columns = [
    {
      key: 'student',
      header: 'Student',
      render: (row) => <Link to={`/students/${row.student.id}`}>{row.student.name}</Link>,
    },
    { key: 'className', header: 'Class' },
    { key: 'roll', header: 'Roll no.', render: (row) => row.student.rollNumber },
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
      <PageHeader
        title="Reports"
        description="Attendance totals per student. Daily, weekly, monthly and semester date ranges arrive in Phase 8, when records are stored in the database."
        actions={
          <button type="button" className="button button--primary" onClick={handleExport}>
            <Download size={16} /> Export CSV
          </button>
        }
      />

      <div className="grid-stats">
        <StatCard icon={Users} label="Students listed" value={allRows.length} tone="blue" />
        <StatCard
          icon={TrendingUp}
          label="Average attendance"
          value={`${summary.average}%`}
          hint={selectedClass ? selectedClass.name : 'All classes'}
          tone="green"
        />
        <StatCard
          icon={UserX}
          label={`Below ${LOW_ATTENDANCE_THRESHOLD}%`}
          value={summary.lowCount}
          tone="red"
        />
      </div>

      <section className="card">
        <ReportFilters
          filters={filters}
          classes={classes}
          subjectOptions={selectedClass?.subjects ?? []}
          onChange={handleFilterChange}
        />
        <DataTable
          columns={columns}
          rows={rows}
          getRowKey={(row) => row.student.id}
          emptyState={
            <EmptyState
              title="No matching students"
              message="Change the filters to see attendance results."
            />
          }
        />
      </section>
    </>
  )
}
