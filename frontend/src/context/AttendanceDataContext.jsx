import { createContext, useCallback, useEffect, useMemo, useState } from 'react'

import attendanceApi from '../services/attendanceService'
import useAuth from '../hooks/useAuth'

export const AttendanceDataContext = createContext(null)

function readLegacy(key) {
  try {
    const value = window.localStorage.getItem(key)
    return value ? JSON.parse(value) : []
  } catch {
    throw new Error(
      `Could not read existing ${key} records. They were left untouched; back up this browser data before retrying.`,
    )
  }
}

function withoutSeedRecords(items, seedIds) {
  const ids = new Set(seedIds)
  return items.filter((item) => !ids.has(item?.id))
}

export function AttendanceDataProvider({ children }) {
  const { user } = useAuth()
  const [students, setStudents] = useState([])
  const [classes, setClasses] = useState([])
  const [sessions, setSessions] = useState([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState('')

  const refresh = useCallback(async () => {
    setIsLoading(true)
    setError('')
    try {
      const [nextStudents, nextClasses, nextSessions] = await Promise.all([
        attendanceApi.listStudents(),
        attendanceApi.listClasses(),
        attendanceApi.listSessions(),
      ])
      setStudents(nextStudents)
      setClasses(nextClasses)
      setSessions(nextSessions)
    } catch (loadError) {
      setError(loadError.response?.data?.detail || loadError.message || 'Unable to load attendance data')
    } finally {
      setIsLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!user) {
      setIsLoading(false)
      setError('')
      return
    }
    const migrate = async () => {
      const legacyStudents = withoutSeedRecords(
        readLegacy('attendanceStudents'),
        ['s1', 's2', 's3', 's4', 's5', 's6', 's7', 's8', 's9', 's10'],
      )
      const legacyClasses = withoutSeedRecords(
        readLegacy('attendanceClasses'),
        ['c1', 'c2', 'c3'],
      )
      const legacySessions = window.localStorage.getItem('attendanceMigrationSessionsDeferred')
        ? []
        : withoutSeedRecords(
          readLegacy('attendanceSessions'),
          ['ss1', 'ss2', 'ss3', 'ss4', 'ss5', 'ss6', 'ss7', 'ss8', 'ss9', 'ss10'],
        )
      if (legacyStudents.length || legacyClasses.length || legacySessions.length) {
        const migrated = await attendanceApi.migrateLocalStorage({
          students: legacyStudents.map((student) => ({ ...student, attendance: {} })),
          classes: legacyClasses,
          // Legacy attendance records cannot be trusted as a location-verified write.
          // Keep them in browser storage for manual reconciliation.
          sessions: [],
        })
        if (
          migrated.students !== legacyStudents.length ||
          migrated.classes !== legacyClasses.length
        ) {
          throw new Error(
            'Some existing records were not confirmed by the server; browser data was preserved.',
          )
        }
        window.localStorage.removeItem('attendanceStudents')
        window.localStorage.removeItem('attendanceClasses')
        if (legacySessions.length) {
          window.localStorage.setItem('attendanceMigrationSessionsDeferred', 'true')
          window.localStorage.setItem('attendanceSessions', JSON.stringify(legacySessions))
          window.localStorage.setItem('attendanceMigrationNotice', `${legacySessions.length} legacy attendance sessions were kept in this browser and were not imported because they lack classroom verification.`)
        } else {
          window.localStorage.removeItem('attendanceSessions')
        }
      }
      await refresh()
    }
    migrate().catch((loadError) => {
      setError(loadError.response?.data?.detail || loadError.message || 'Unable to load attendance data')
      setIsLoading(false)
    })
  }, [refresh, user])

  const addStudent = useCallback(async (values) => {
    const student = await attendanceApi.createStudent(values)
    setStudents((current) => [...current, student].sort((a, b) => a.studentCode.localeCompare(b.studentCode)))
    return student
  }, [])

  const setFaceRegistered = useCallback(async (studentId, registered) => {
    const updated = await attendanceApi.setFaceRegistered(studentId, registered)
    setStudents((current) => current.map((student) => (student.id === studentId ? updated : student)))
    return updated
  }, [])

  const updateStudent = useCallback(async (studentId, values) => {
    const updated = await attendanceApi.updateStudent(studentId, values)
    setStudents((current) => current.map((student) => (student.id === studentId ? updated : student)))
    return updated
  }, [])

  const deleteStudent = useCallback(async (studentId) => {
    await attendanceApi.deleteStudent(studentId)
    setStudents((current) => current.filter((student) => student.id !== studentId))
  }, [])

  const addClass = useCallback(async (values) => {
    const classItem = await attendanceApi.createClass(values)
    setClasses((current) => [...current, classItem].sort((a, b) => a.name.localeCompare(b.name)))
    return classItem
  }, [])

  const updateClass = useCallback(async (classId, values) => {
    const updated = await attendanceApi.updateClass(classId, values)
    setClasses((current) => current.map((classItem) => (classItem.id === classId ? updated : classItem)))
    return updated
  }, [])

  const deleteClass = useCallback(async (classId) => {
    await attendanceApi.deleteClass(classId)
    setClasses((current) => current.filter((classItem) => classItem.id !== classId))
  }, [])

  const recordSession = useCallback(async (session, records) => {
    const created = await attendanceApi.createSession({ ...session, records })
    setSessions((current) => [created, ...current])
    await refresh()
    return created
  }, [refresh])

  const value = useMemo(() => ({
    students,
    classes,
    teachers: [],
    sessions,
    isLoading,
    error,
    refresh,
    addStudent,
    updateStudent,
    deleteStudent,
    setFaceRegistered,
    addClass,
    updateClass,
    deleteClass,
    recordSession,
  }), [
    students, classes, sessions, isLoading, error, refresh, addStudent, updateStudent,
    deleteStudent, setFaceRegistered, addClass, updateClass, deleteClass, recordSession,
  ])

  return <AttendanceDataContext.Provider value={value}>{children}</AttendanceDataContext.Provider>
}
