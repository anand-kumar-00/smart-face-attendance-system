import { daysAgoISO, formatWeekday, toLocalISODate } from './format'

export const LOW_ATTENDANCE_THRESHOLD = 75
export const GOOD_ATTENDANCE_THRESHOLD = 85

export const ATTENDANCE_STATUSES = ['present', 'late', 'absent', 'excused']

export const STATUS_LABELS = {
  present: 'Present',
  late: 'Late',
  absent: 'Absent',
  excused: 'Excused',
}

export const STATUS_VARIANTS = {
  present: 'success',
  late: 'warning',
  absent: 'danger',
  excused: 'neutral',
}

export const METHOD_LABELS = {
  manual: 'Manual',
  'session-end': 'Session end',
  face: 'Face recognition',
  'face-recognition': 'Face recognition',
}

export const EXTRA_LECTURE_LABEL = 'Extra lecture (not on schedule)'

/** Attendance Percentage = (Classes Attended / Total Classes Conducted) x 100, one decimal. */
export function calculatePercentage(attended, conducted) {
  if (!conducted) return 0
  return Math.round((attended / conducted) * 1000) / 10
}

export function getPercentageVariant(percentage) {
  if (percentage >= GOOD_ATTENDANCE_THRESHOLD) return 'success'
  if (percentage >= LOW_ATTENDANCE_THRESHOLD) return 'warning'
  return 'danger'
}

export function getSessionTotal(session) {
  return session.present + session.late + session.absent + session.excused
}

/** Late students still attended the lecture, so they count as attended. */
export function getSessionRate(session) {
  return calculatePercentage(session.present + session.late, getSessionTotal(session))
}

export function summarizeSessions(sessions) {
  const totals = sessions.reduce(
    (sum, session) => ({
      present: sum.present + session.present,
      late: sum.late + session.late,
      absent: sum.absent + session.absent,
      excused: sum.excused + session.excused,
    }),
    { present: 0, late: 0, absent: 0, excused: 0 },
  )
  return { ...totals, total: totals.present + totals.late + totals.absent + totals.excused }
}

/** One point per day (oldest first). Days without sessions are skipped. */
export function buildDailyTrend(sessions, days = 7) {
  const trend = []
  for (let offset = days - 1; offset >= 0; offset -= 1) {
    const date = daysAgoISO(offset)
    const summary = summarizeSessions(sessions.filter((session) => session.date === date))
    if (summary.total > 0) {
      trend.push({
        date,
        label: formatWeekday(date),
        value: calculatePercentage(summary.present + summary.late, summary.total),
      })
    }
  }
  return trend
}

/** Totals for one student, optionally limited to a single subject. */
export function summarizeStudent(student, subject = '') {
  const entries = subject
    ? [student.attendance[subject]].filter(Boolean)
    : Object.values(student.attendance)
  const conducted = entries.reduce((sum, entry) => sum + entry.conducted, 0)
  const attended = entries.reduce((sum, entry) => sum + entry.attended, 0)
  return {
    conducted,
    attended,
    missed: conducted - attended,
    percentage: calculatePercentage(attended, conducted),
  }
}

export function getLectureOptions(classItem, subject) {
  if (!classItem || !subject) return []
  const scheduled = classItem.schedule
    .filter((slot) => slot.subject === subject)
    .map((slot) => `${slot.day} ${slot.start} - ${slot.end}`)
  return [...scheduled, EXTRA_LECTURE_LABEL]
}

function getMinutesFromTime(time) {
  const match = /^([01]\d|2[0-3]):([0-5]\d)$/.exec(time)
  return match ? Number(match[1]) * 60 + Number(match[2]) : null
}

/** Returns the scheduled class slots that are active at the given local time. */
export function getScheduledSlotsAt(classes, date = new Date()) {
  const weekdays = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
  const weekday = weekdays[date.getDay()]
  const currentMinutes = date.getHours() * 60 + date.getMinutes()
  const dateKey = toLocalISODate(date)

  return classes.flatMap((classItem) =>
    (classItem.schedule ?? []).flatMap((slot) => {
      if (slot.day !== weekday) return []
      const start = getMinutesFromTime(slot.start)
      const end = getMinutesFromTime(slot.end)
      if (
        start === null ||
        end === null ||
        start >= end ||
        currentMinutes < start ||
        currentMinutes >= end
      ) {
        return []
      }

      const endsAt = new Date(date)
      endsAt.setHours(Math.floor(end / 60), end % 60, 0, 0)

      return [
        {
          classItem,
          slot,
          endsAt,
          lecture: `${slot.day} ${slot.start} - ${slot.end}`,
          scheduleKey: `${dateKey}:${classItem.id}:${slot.subject}:${slot.start}:${slot.end}`,
        },
      ]
    }),
  )
}
