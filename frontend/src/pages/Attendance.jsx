import { Users } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'

import AttendanceRoster from '../components/attendance/AttendanceRoster'
import RecognitionPanel from '../components/attendance/RecognitionPanel'
import SessionControls from '../components/attendance/SessionControls'
import SessionSetupForm from '../components/attendance/SessionSetupForm'
import FaceCamera from '../components/camera/FaceCamera'
import EmptyState from '../components/common/EmptyState'
import StatusBadge from '../components/common/StatusBadge'
import PageHeader from '../components/layout/PageHeader'
import useAttendanceData from '../hooks/useAttendanceData'
import useLocalStorage from '../hooks/useLocalStorage'
import useToast from '../hooks/useToast'
import {
  ATTENDANCE_STATUSES,
  STATUS_LABELS,
  STATUS_VARIANTS,
  getLectureOptions,
  getScheduledSlotsAt,
} from '../utils/attendance'
import { formatTimeNow, toLocalISODate } from '../utils/format'

const INITIAL_SETUP = { classId: '', subject: '', lecture: '' }

export default function Attendance() {
  const { classes, students, sessions, recordSession } = useAttendanceData()
  const toast = useToast()
  const [recognitionSettings] = useLocalStorage('recognitionSettings', {
    similarityThreshold: 0.35,
    requiredFrames: 3,
    minFaceSize: 80,
  })

  const [setup, setSetup] = useState(INITIAL_SETUP)
  const [status, setStatus] = useState('idle') // idle | running | paused | stopped
  const [marks, setMarks] = useState({}) // { [studentId]: { status, method, time } }
  const [recognizedStudents, setRecognizedStudents] = useState([])
  const [unknownFaceCount, setUnknownFaceCount] = useState(0)
  const activeSessionRef = useRef(null)
  const attemptedSchedulesRef = useRef(new Set())
  const startSessionRef = useRef(null)
  const stopSessionRef = useRef(null)
  const consecutiveMatchesRef = useRef({})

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

  const startSession = (sessionSetup, scheduledSlot = null) => {
    const sessionRoster = students.filter((student) => student.classId === sessionSetup.classId)
    if (sessionRoster.length === 0) {
      toast.error('This class has no students yet. Add students first.')
      return
    }

    const startedAt = new Date()
    activeSessionRef.current = { setup: sessionSetup, startedAt, scheduledSlot }
    setSetup(sessionSetup)
    setMarks({})
    setRecognizedStudents([])
    setUnknownFaceCount(0)
    consecutiveMatchesRef.current = {}
    setStatus('running')
    toast.info(
      scheduledSlot
        ? `Attendance started automatically for ${scheduledSlot.classItem.name}.`
        : 'Session started. Camera recognition is active; confirm attendance manually.',
    )
  }

  const stopSession = async () => {
    const activeSession = activeSessionRef.current
    if (!activeSession) return

    const stoppedAt = formatTimeNow()
    const finalMarks = { ...marks }
    const sessionRoster = students.filter(
      (student) => student.classId === activeSession.setup.classId,
    )
    sessionRoster.forEach((student) => {
      if (!finalMarks[student.id]) {
        finalMarks[student.id] = { status: 'absent', method: 'session-end', time: stoppedAt }
      }
    })
    setMarks(finalMarks)
    const totals = { present: 0, late: 0, absent: 0, excused: 0 }
    sessionRoster.forEach((student) => {
      totals[finalMarks[student.id].status] += 1
    })
    try {
      await recordSession(
      {
        classId: activeSession.setup.classId,
        subject: activeSession.setup.subject,
        lecture: activeSession.setup.lecture,
        date: toLocalISODate(activeSession.startedAt),
        startTime: formatTimeNow(activeSession.startedAt),
        ...(activeSession.scheduledSlot && {
          scheduleKey: activeSession.scheduledSlot.scheduleKey,
        }),
        ...totals,
      },
      sessionRoster.map((student) => ({
        studentId: student.id,
        status: finalMarks[student.id].status,
      })),
      )
    } catch (error) {
      toast.error(error.response?.data?.detail || error.message || 'Could not save attendance session')
      return
    }
    activeSessionRef.current = null
    setStatus('stopped')
    toast.success('Session saved. Students who were not marked are now Absent.')
  }

  startSessionRef.current = startSession
  stopSessionRef.current = stopSession

  useEffect(() => {
    const checkSchedule = () => {
      const now = new Date()
      const activeSession = activeSessionRef.current

      if (activeSession?.scheduledSlot) {
        if (now >= activeSession.scheduledSlot.endsAt) {
          stopSessionRef.current?.()
        }
        return
      }

      const scheduledSlots = getScheduledSlotsAt(classes, now)
      if (scheduledSlots.length > 1) {
        const conflictKey = `conflict:${toLocalISODate(now)}:${scheduledSlots
          .map(({ scheduleKey }) => scheduleKey)
          .sort()
          .join('|')}`
        if (!attemptedSchedulesRef.current.has(conflictKey)) {
          attemptedSchedulesRef.current.add(conflictKey)
          toast.error('Overlapping classes are scheduled now. Automatic attendance was not started.')
        }
        return
      }

      if (scheduledSlots.length === 0) return
      const [scheduledSlot] = scheduledSlots
      if (activeSession) {
        attemptedSchedulesRef.current.add(scheduledSlot.scheduleKey)
        return
      }
      if (attemptedSchedulesRef.current.has(scheduledSlot.scheduleKey)) return

      attemptedSchedulesRef.current.add(scheduledSlot.scheduleKey)
      const date = toLocalISODate(now)
      const alreadyRecorded = sessions.some(
        (session) =>
          session.scheduleKey === scheduledSlot.scheduleKey ||
          (session.date === date &&
            session.classId === scheduledSlot.classItem.id &&
            session.subject === scheduledSlot.slot.subject &&
            session.lecture === scheduledSlot.lecture),
      )
      if (alreadyRecorded) return

      startSessionRef.current?.(
        {
          classId: scheduledSlot.classItem.id,
          subject: scheduledSlot.slot.subject,
          lecture: scheduledSlot.lecture,
        },
        scheduledSlot,
      )
    }

    const intervalId = window.setInterval(checkSchedule, 1000)
    checkSchedule()
    return () => window.clearInterval(intervalId)
  }, [classes, sessions, toast])

  const handleStart = () => startSession(setup)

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

    const requiredFrames = Math.max(
      1,
      Math.min(10, Math.round(Number(recognitionSettings.requiredFrames) || 3)),
    )
    const previousMatches = consecutiveMatchesRef.current
    const matchedIds = new Set(rosterMatches.map((match) => match.id))
    const nextMatches = {}
    matchedIds.forEach((studentId) => {
      nextMatches[studentId] = (previousMatches[studentId] || 0) + 1
    })
    consecutiveMatchesRef.current = nextMatches
    const confirmedMatches = rosterMatches.filter(
      (match) => nextMatches[match.id] >= requiredFrames,
    )

    setRecognizedStudents(confirmedMatches)
    setUnknownFaceCount(result.unknown_count + offRosterCount)
    setMarks((current) => {
      const next = { ...current }
      confirmedMatches.forEach((match) => {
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
          onStop={stopSession}
        />
        <p className="form-field__hint" role="status">
          Scheduled classes start and save attendance automatically while this page is open.
          Allow camera access before class; students not marked by the scheduled end are marked absent.
        </p>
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
              message="Choose a class, subject and lecture, then start a session to load the roster."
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
