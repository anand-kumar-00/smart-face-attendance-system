import { CalendarCheck } from 'lucide-react'

import { getPercentageVariant, getSessionRate, getSessionTotal } from '../../utils/attendance'
import { formatDate } from '../../utils/format'
import DataTable from '../common/DataTable'
import EmptyState from '../common/EmptyState'
import StatusBadge from '../common/StatusBadge'

export default function RecentSessionsTable({ sessions, classNameById }) {
  const columns = [
    { key: 'class', header: 'Class', render: (s) => classNameById.get(s.classId) ?? 'Deleted class' },
    { key: 'subject', header: 'Subject' },
    { key: 'date', header: 'Date', render: (s) => `${formatDate(s.date)}, ${s.startTime}` },
    {
      key: 'attended',
      header: 'Attended',
      render: (s) => `${s.present + s.late} / ${getSessionTotal(s)}`,
    },
    {
      key: 'rate',
      header: 'Rate',
      render: (s) => {
        const rate = getSessionRate(s)
        return <StatusBadge variant={getPercentageVariant(rate)}>{rate}%</StatusBadge>
      },
    },
  ]

  return (
    <DataTable
      columns={columns}
      rows={sessions}
      getRowKey={(session) => session.id}
      emptyState={
        <EmptyState
          icon={CalendarCheck}
          title="No sessions yet"
          message="Start an attendance session to see it here."
        />
      }
    />
  )
}
