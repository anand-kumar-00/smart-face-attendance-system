import { BookOpen, TrendingUp, UserCheck, UserX, Users } from 'lucide-react'
import { useMemo } from 'react'

import AttendanceTrendChart from '../components/dashboard/AttendanceTrendChart'
import RecentSessionsTable from '../components/dashboard/RecentSessionsTable'
import StatCard from '../components/dashboard/StatCard'
import SystemStatusCard from '../components/dashboard/SystemStatusCard'
import TodaySummary from '../components/dashboard/TodaySummary'
import PageHeader from '../components/layout/PageHeader'
import useAttendanceData from '../hooks/useAttendanceData'
import useHealthCheck from '../hooks/useHealthCheck'
import { buildDailyTrend, calculatePercentage, summarizeSessions } from '../utils/attendance'
import { toLocalISODate } from '../utils/format'

export default function Dashboard() {
  const { students, classes, sessions } = useAttendanceData()
  const { health, isLoading, error, refresh } = useHealthCheck()
  const today = toLocalISODate()

  const { todaySummary, overallPercentage, trend, recentSessions } = useMemo(() => {
    const overall = summarizeSessions(sessions)
    return {
      todaySummary: summarizeSessions(sessions.filter((session) => session.date === today)),
      overallPercentage: calculatePercentage(overall.present + overall.late, overall.total),
      trend: buildDailyTrend(sessions),
      recentSessions: [...sessions]
        .sort((a, b) => b.date.localeCompare(a.date) || b.startTime.localeCompare(a.startTime))
        .slice(0, 5),
    }
  }, [sessions, today])

  const classNameById = useMemo(
    () => new Map(classes.map((classItem) => [classItem.id, classItem.name])),
    [classes],
  )

  return (
    <>
      <PageHeader title="Dashboard" description="Overview of today's attendance and recent activity." />

      <div className="grid-stats">
        <StatCard icon={Users} label="Total students" value={students.length} tone="blue" />
        <StatCard icon={BookOpen} label="Total classes" value={classes.length} tone="navy" />
        <StatCard
          icon={UserCheck}
          label="Present today"
          value={todaySummary.present + todaySummary.late}
          hint="Includes late arrivals"
          tone="green"
        />
        <StatCard icon={UserX} label="Absent today" value={todaySummary.absent} tone="red" />
        <StatCard
          icon={TrendingUp}
          label="Attendance rate"
          value={`${overallPercentage}%`}
          hint="Last 7 days"
          tone="amber"
        />
      </div>

      <div className="grid-main">
        <section className="card">
          <div className="card__header">
            <h2>Attendance trend</h2>
            <span className="card__meta">Last 7 days</span>
          </div>
          <AttendanceTrendChart data={trend} />
        </section>

        <section className="card">
          <div className="card__header">
            <h2>Today&apos;s summary</h2>
          </div>
          <TodaySummary summary={todaySummary} />
        </section>
      </div>

      <div className="grid-main">
        <section className="card">
          <div className="card__header">
            <h2>Recent sessions</h2>
          </div>
          <RecentSessionsTable sessions={recentSessions} classNameById={classNameById} />
        </section>

        <SystemStatusCard health={health} isLoading={isLoading} error={error} onRefresh={refresh} />
      </div>
    </>
  )
}
