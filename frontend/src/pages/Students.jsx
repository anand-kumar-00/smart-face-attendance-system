import { Plus, Search } from 'lucide-react'
import { useMemo, useState } from 'react'

import ConfirmDialog from '../components/common/ConfirmDialog'
import PageHeader from '../components/layout/PageHeader'
import StudentFormModal from '../components/students/StudentFormModal'
import StudentTable from '../components/students/StudentTable'
import useAttendanceData from '../hooks/useAttendanceData'
import useToast from '../hooks/useToast'
import { deleteFace, registerFace } from '../services/faceService'

export default function Students() {
  const {
    students,
    classes,
    addStudent,
    updateStudent,
    refresh,
    deleteStudent,
  } = useAttendanceData()
  const toast = useToast()

  const [search, setSearch] = useState('')
  const [classFilter, setClassFilter] = useState('')
  const [formState, setFormState] = useState(null) // null = closed, { student } = open
  const [studentToDelete, setStudentToDelete] = useState(null)

  const classNameById = useMemo(
    () => new Map(classes.map((classItem) => [classItem.id, classItem.name])),
    [classes],
  )

  const filteredStudents = useMemo(() => {
    const query = search.trim().toLowerCase()
    return students.filter((student) => {
      const matchesClass = !classFilter || student.classId === classFilter
      const matchesSearch =
        !query ||
        [student.name, student.email, student.studentCode, student.rollNumber].some((field) =>
          field.toLowerCase().includes(query),
        )
      return matchesClass && matchesSearch
    })
  }, [students, search, classFilter])

  const handleSubmit = async (values) => {
    const { faceImage, ...studentValues } = values
    let savedStudent
    try {
      if (formState.student) {
        savedStudent = await updateStudent(formState.student.id, studentValues)
      } else {
        savedStudent = await addStudent(studentValues)
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || error.message || 'Could not save student')
      return
    }

    if (faceImage) {
      try {
        await registerFace(savedStudent.id, faceImage, true)
        await refresh()
        toast.success(`Face registered for ${studentValues.name}`)
      } catch (error) {
        toast.error(
          `Student saved, but face registration failed: ${error.response?.data?.detail || error.message}`,
        )
      }
    } else {
      toast.success(
        formState.student ? `${studentValues.name} was updated` : `${studentValues.name} was added`,
      )
    }
    setFormState(null)
  }

  const handleConfirmDelete = async () => {
    if (studentToDelete.faceRegistered) {
      try {
        await deleteFace(studentToDelete.id)
      } catch (error) {
        toast.error(`Could not remove the face template: ${error.message}`)
        return
      }
    }
    try {
      await deleteStudent(studentToDelete.id)
    } catch (error) {
      toast.error(error.response?.data?.detail || error.message || 'Could not delete student')
      return
    }
    toast.success(`${studentToDelete.name} was removed`)
    setStudentToDelete(null)
  }

  return (
    <>
      <PageHeader
        title="Students"
        description="Add, edit and search the students registered for attendance."
        actions={
          <button
            type="button"
            className="button button--primary"
            disabled={classes.length === 0}
            title={classes.length === 0 ? 'Create a class first' : undefined}
            onClick={() => setFormState({ student: null })}
          >
            <Plus size={16} /> Add student
          </button>
        }
      />

      <section className="card">
        <div className="toolbar">
          <div className="toolbar__search">
            <Search size={18} />
            <input
              type="search"
              className="input"
              placeholder="Search by name, email, ID or roll number"
              aria-label="Search students"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
          <select
            className="input toolbar__select"
            aria-label="Filter by class"
            value={classFilter}
            onChange={(event) => setClassFilter(event.target.value)}
          >
            <option value="">All classes</option>
            {classes.map((classItem) => (
              <option key={classItem.id} value={classItem.id}>
                {classItem.name}
              </option>
            ))}
          </select>
        </div>

        <StudentTable
          students={filteredStudents}
          classNameById={classNameById}
          onEdit={(student) => setFormState({ student })}
          onRegisterFace={(student) => setFormState({ student, registerFace: true })}
          onDelete={setStudentToDelete}
        />
      </section>

      {formState && (
        <StudentFormModal
          student={formState.student}
          registerFace={formState.registerFace}
          classes={classes}
          onSubmit={handleSubmit}
          onClose={() => setFormState(null)}
        />
      )}

      {studentToDelete && (
        <ConfirmDialog
          title="Delete student"
          message={`Remove ${studentToDelete.name}? Their student profile and face template will be deleted. Saved session records remain in attendance history, but will no longer be linked to this student profile. This cannot be undone.`}
          onConfirm={handleConfirmDelete}
          onCancel={() => setStudentToDelete(null)}
        />
      )}
    </>
  )
}
