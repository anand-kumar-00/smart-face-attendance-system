import { Users } from 'lucide-react'
import { useMemo, useState } from 'react'

import AttendanceRoster from '../components/attendance/AttendanceRoster'
import RecognitionPanel from '../components/attendance/RecognitionPanel'
import SessionControls from '../components/attendance/SessionControls'
import SessionSetupForm from '../components/attendance/SessionSetupForm'
import FaceCamera from '../components/camera/FaceCamera'
import EmptyState from '../components/common/EmptyState'
import StatusBadge from '../components/common/StatusBadge'
import PageHeader from '../components/layout/PageHeader'
import useDemoData from '../hooks/useDemoData'
import useToast from '../hooks/useToast'
import {
  ATTENDANCE_STATUSES,
  STATUS_LABELS,
  STATUS_VARIANTS,
  getLectureOptions,
} from '../utils/attendance'
import { formatTimeNow, toLocalISODate } from '../utils/format'

const INITIAL_SETUP = { classId: '', subject: '', lecture: '' }

export default function Attendance() {
  const { classes, students, recordSession } = useDemoData()
  const toast = useToast()

  const [setup, setSetup] = useState(INITIAL_SETUP)
  const [status, setStatus] = useState('idle') // idle | running | paused | stopped
  const [marks, setMarks] = useState({}) // { [studentId]: { status, method, time } }
  const [recognizedStudents, setRecognizedStudents] = useState([])
  const [unknownFaceCount, setUnknownFaceCount] = useState(0)
  const [sessionStartedAt, setSessionStartedAt] = useState(null)

  const selectedClass = classes.find((classItem) => classItem.id === setup.classId)
  const roster = useMemo(
    () => students.filter((student) => student.classId === setup.classId),
    [students, setup.classId],
  )
  const lectureOptions = useMemo(
    () => getLectureOptions(selectedClass, setup.subject),
    [selectedClass, setup.subject],
  )

  const isSessionActive = status === 'running' || status === 'paused'
  const canStart = Boolean(setup.classId && setup.subject && setup.lecture)

  const markCounts = useMemo(() => {
    const counts = { present: 0, late: 0, absent: 0, excused: 0 }
    Object.values(marks).forEach((mark) => {
      counts[mark.status] += 1
    })
    return counts
  }, [marks])
  const unmarkedCount = roster.length - Object.keys(marks).length

  const handleSetupChange = (field, value) => {
    setSetup((current) => {
      if (field === 'classId') return { classId: value, subject: '', lecture: '' }
      if (field === 'subject') return { ...current, subject: value, lecture: '' }
      return { ...current, [field]: value }
    })
    // Changing the setup after a finished session starts a clean slate
    if (status === 'stopped') {
      setStatus('idle')
      setMarks({})
    }
  }

  const handleStart = () => {
    if (roster.length === 0) {
      toast.error('This class has no students yet. Add students first.')
      return
    }
    setMarks({})
    setRecognizedStudents([])
    setUnknownFaceCount(0)
    setSessionStartedAt(new Date())
    setStatus('running')
    toast.info('Session started. Camera recognition is active; confirm attendance manually.')
  }

  const handleStop = () => {
    const stoppedAt = formatTimeNow()
    const finalMarks = { ...marks }
    roster.forEach((student) => {
      if (!finalMarks[student.id]) {
        finalMarks[student.id] = { status: 'absent', method: 'session-end', time: stoppedAt }
      }
    })
    setMarks(finalMarks)
    const totals = { present: 0, late: 0, absent: 0, excused: 0 }
    roster.forEach((student) => {
      totals[finalMarks[student.id].status] += 1
    })
    recordSession({
      classId: setup.classId,
      subject: setup.subject,
      lecture: setup.lecture,
      date: toLocalISODate(sessionStartedAt ?? new Date()),
      startTime: formatTimeNow(sessionStartedAt ?? new Date()),
      ...totals,
    }, roster.map((student) => ({
      studentId: student.id,
      status: finalMarks[student.id].status,
    })))
    setStatus('stopped')
    toast.success('Session saved. Students who were not marked are now Absent.')
  }

  const handleMark = (studentId, newStatus) => {
    setMarks((current) => ({
      ...current,
      [studentId]: { status: newStatus, method: 'manual', time: formatTimeNow() },
    }))
  }

  const handleRecognitionResults = (result) => {
    const rosterById = new Map(
      roster.filter((student) => student.faceRegistered).map((student) => [student.id, student]),
    )
    const rosterMatches = result.matches
      .filter((match) => match.student_id && rosterById.has(match.student_id))
      .map((match) => ({
        id: match.student_id,
        name: rosterById.get(match.student_id).name,
        confidence: match.confidence,
      }))
    const offRosterCount = result.matches.filter(
      (match) => match.student_id && !rosterById.has(match.student_id),
    ).length

    setRecognizedStudents(rosterMatches)
    setUnknownFaceCount(result.unknown_count + offRosterCount)
    setMarks((current) => {
      const next = { ...current }
      rosterMatches.forEach((match) => {
        if (!next[match.id]) {
          next[match.id] = { status: 'present', method: 'face-recognition', time: formatTimeNow() }
        }
      })
      return next
    })
  }

  return (
    <>
      <PageHeader
        title="Attendance"
        description="Set up a session and run it. Face matches mark students present; review the roster and correct any mistakes."
      />

      <section className="card">
        <div className="card__header">
          <h2>Session setup</h2>
        </div>
        <SessionSetupForm
          classes={classes}
          subjectOptions={selectedClass?.subjects ?? []}
          lectureOptions={lectureOptions}
          setup={setup}
          onChange={handleSetupChange}
          disabled={isSessionActive}
        />
        <SessionControls
          status={status}
          canStart={canStart}
          onStart={handleStart}
          onPause={() => setStatus('paused')}
          onResume={() => setStatus('running')}
          onStop={handleStop}
        />
      </section>

      <div className="grid-attendance">
        <div className="stack">
          <section className="card">
            <div className="card__header">
              <h2>Camera preview</h2>
            </div>
            <FaceCamera status={status} onResults={handleRecognitionResults} />
          </section>

          <section className="card">
            <div className="card__header">
              <h2>Recognition</h2>
            </div>
            <RecognitionPanel
              recognizedStudents={recognizedStudents}
              unknownFaceCount={unknownFaceCount}
            />
          </section>
        </div>

        <section className="card">
          <div className="card__header">
            <h2>Class roster</h2>
            {selectedClass && <span className="card__meta">{selectedClass.name}</span>}
          </div>

          {status === 'idle' ? (
            <EmptyState
              icon={Users}
              title="No session running"
              message="Choose a class, subject and lecture, then start a session to load the roster. Completed sessions are saved in this browser."
            />
          ) : (
            <>
              <div className="mark-summary">
                {ATTENDANCE_STATUSES.map((attendanceStatus) => (
                  <StatusBadge key={attendanceStatus} variant={STATUS_VARIANTS[attendanceStatus]}>
                    {STATUS_LABELS[attendanceStatus]}: {markCounts[attendanceStatus]}
                  </StatusBadge>
                ))}
                <StatusBadge variant="neutral">Not marked: {unmarkedCount}</StatusBadge>
              </div>
              <AttendanceRoster
                students={roster}
                marks={marks}
                canEdit={isSessionActive}
                onMark={handleMark}
              />
            </>
          )}
        </section>
      </div>
    </>
  )
}
