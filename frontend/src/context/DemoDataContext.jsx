import { createContext, useCallback, useMemo, useState } from 'react'

import useLocalStorage from '../hooks/useLocalStorage'
import { toLocalISODate } from '../utils/format'
import { mockClasses, mockSessions, mockStudents, mockTeachers } from '../utils/mockData'

export const DemoDataContext = createContext(null)

// crypto.randomUUID() only exists on https/localhost, so build ids by hand
function createId(prefix) {
  return `${prefix}${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`
}

function nextStudentCode(students) {
  const highest = students.reduce((max, student) => {
    const number = Number.parseInt(student.studentCode.replace('STU-', ''), 10)
    return Number.isNaN(number) ? max : Math.max(max, number)
  }, 0)
  return `STU-${String(highest + 1).padStart(3, '0')}`
}

export function DemoDataProvider({ children }) {
  const [students, setStudents] = useLocalStorage('attendanceStudents', mockStudents)
  const [classes, setClasses] = useLocalStorage('attendanceClasses', mockClasses)
  const [sessions, setSessions] = useLocalStorage('attendanceSessions', mockSessions)

  const addStudent = useCallback((values) => {
    const student = {
      ...values,
      id: createId('s'),
      studentCode: nextStudentCode(students),
      registeredOn: toLocalISODate(),
      faceRegistered: false,
      attendance: {},
    }
    setStudents((current) => [...current, student])
    return student
  }, [students])

  const setFaceRegistered = useCallback((studentId, registered) => {
    setStudents((current) =>
      current.map((student) =>
        student.id === studentId ? { ...student, faceRegistered: registered } : student,
      ),
    )
  }, [])

  const updateStudent = useCallback((studentId, values) => {
    setStudents((current) =>
      current.map((student) => {
        if (student.id !== studentId) return student
        // Subject history belongs to the old class, so a class change starts fresh
        const classChanged = values.classId !== student.classId
        return { ...student, ...values, attendance: classChanged ? {} : student.attendance }
      }),
    )
  }, [])

  const deleteStudent = useCallback((studentId) => {
    setStudents((current) => current.filter((student) => student.id !== studentId))
  }, [])

  const addClass = useCallback((values) => {
    setClasses((current) => [...current, { ...values, id: createId('c') }])
  }, [])

  const updateClass = useCallback((classId, values) => {
    setClasses((current) =>
      current.map((classItem) => (classItem.id === classId ? { ...classItem, ...values } : classItem)),
    )
  }, [])

  const deleteClass = useCallback((classId) => {
    setClasses((current) => current.filter((classItem) => classItem.id !== classId))
  }, [])

  const recordSession = useCallback((session, records) => {
    setSessions((current) => [{ ...session, id: createId('ss') }, ...current])
    const recordsByStudentId = new Map(records.map((record) => [record.studentId, record.status]))
    setStudents((current) =>
      current.map((student) => {
        const status = recordsByStudentId.get(student.id)
        if (!status) return student
        const previous = student.attendance[session.subject] ?? { conducted: 0, attended: 0 }
        return {
          ...student,
          attendance: {
            ...student.attendance,
            [session.subject]: {
              conducted: previous.conducted + 1,
              attended: previous.attended + (status === 'present' || status === 'late' ? 1 : 0),
            },
          },
        }
      }),
    )
  }, [setSessions, setStudents])

  const value = useMemo(
    () => ({
      students,
      classes,
      teachers: mockTeachers,
      sessions,
      addStudent,
      updateStudent,
      deleteStudent,
      setFaceRegistered,
      addClass,
      updateClass,
      deleteClass,
      recordSession,
    }),
    [
      students,
      classes,
      sessions,
      addStudent,
      updateStudent,
      deleteStudent,
      setFaceRegistered,
      addClass,
      updateClass,
      deleteClass,
      recordSession,
    ],
  )

  return <DemoDataContext.Provider value={value}>{children}</DemoDataContext.Provider>
}
