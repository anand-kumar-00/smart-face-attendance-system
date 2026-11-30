import { Plus } from 'lucide-react'
import { useMemo, useState } from 'react'

import ClassFormModal from '../components/classes/ClassFormModal'
import ClassTable from '../components/classes/ClassTable'
import ConfirmDialog from '../components/common/ConfirmDialog'
import PageHeader from '../components/layout/PageHeader'
import useAttendanceData from '../hooks/useAttendanceData'
import useToast from '../hooks/useToast'

export default function Classes() {
  const { classes, students, teachers, addClass, updateClass, deleteClass } = useAttendanceData()
  const toast = useToast()

  const [formState, setFormState] = useState(null) // null = closed, { classItem } = open
  const [classToDelete, setClassToDelete] = useState(null)

  const teacherNameById = useMemo(
    () => new Map(teachers.map((teacher) => [teacher.id, teacher.name])),
    [teachers],
  )

  const studentCountByClass = useMemo(() => {
    const counts = new Map()
    students.forEach((student) => counts.set(student.classId, (counts.get(student.classId) ?? 0) + 1))
    return counts
  }, [students])

  const handleSubmit = async (values) => {
    try {
      if (formState.classItem) {
        await updateClass(formState.classItem.id, values)
        toast.success(`${values.name} was updated`)
      } else {
        await addClass(values)
        toast.success(`${values.name} was created`)
      }
      setFormState(null)
    } catch (error) {
      toast.error(error.response?.data?.detail || error.message || 'Could not save class')
    }
  }

  const requestDelete = (classItem) => {
    const studentCount = studentCountByClass.get(classItem.id) ?? 0
    if (studentCount > 0) {
      toast.error(`${classItem.name} still has ${studentCount} student(s). Move or remove them first.`)
      return
    }
    setClassToDelete(classItem)
  }

  const handleConfirmDelete = async () => {
    try {
      await deleteClass(classToDelete.id)
      toast.success(`${classToDelete.name} was deleted`)
      setClassToDelete(null)
    } catch (error) {
      toast.error(error.response?.data?.detail || error.message || 'Could not delete class')
    }
  }

  return (
    <>
      <PageHeader
        title="Classes"
        description="Manage classes, teachers, subjects and weekly schedules. Students join a class from the Students page."
        actions={
          <button
            type="button"
            className="button button--primary"
            onClick={() => setFormState({ classItem: null })}
          >
            <Plus size={16} /> Add class
          </button>
        }
      />

      <section className="card">
        <ClassTable
          classes={classes}
          teacherNameById={teacherNameById}
          studentCountByClass={studentCountByClass}
          onEdit={(classItem) => setFormState({ classItem })}
          onDelete={requestDelete}
        />
      </section>

      {formState && (
        <ClassFormModal
          classItem={formState.classItem}
          teachers={teachers}
          onSubmit={handleSubmit}
          onClose={() => setFormState(null)}
        />
      )}

      {classToDelete && (
        <ConfirmDialog
          title="Delete class"
          message={`Delete ${classToDelete.name}? Its subjects and schedule will be removed. This cannot be undone.`}
          onConfirm={handleConfirmDelete}
          onCancel={() => setClassToDelete(null)}
        />
      )}
    </>
  )
}
