import { Plus, Trash2 } from 'lucide-react'
import { useMemo, useState } from 'react'

import FormField from '../common/FormField'
import Modal from '../common/Modal'

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
const NEW_SLOT = { day: 'Mon', start: '09:00', end: '10:00', subject: '' }

function parseSubjects(text) {
  return [...new Set(text.split(',').map((subject) => subject.trim()).filter(Boolean))]
}

/** Pass `classItem` to edit, or leave it out to add. Mount it only while the form is open. */
export default function ClassFormModal({ classItem, teachers, onSubmit, onClose }) {
  const isEditing = Boolean(classItem)
  const [name, setName] = useState(classItem?.name ?? '')
  const [teacherId, setTeacherId] = useState(classItem?.teacherId ?? '')
  const [subjectsText, setSubjectsText] = useState(classItem ? classItem.subjects.join(', ') : '')
  const [schedule, setSchedule] = useState(classItem?.schedule ?? [])
  const [errors, setErrors] = useState({})

  const subjects = useMemo(() => parseSubjects(subjectsText), [subjectsText])

  const updateSlot = (index, field, value) => {
    setSchedule((current) =>
      current.map((slot, slotIndex) => (slotIndex === index ? { ...slot, [field]: value } : slot)),
    )
  }
  const addSlot = () => setSchedule((current) => [...current, { ...NEW_SLOT }])
  const removeSlot = (index) =>
    setSchedule((current) => current.filter((_, slotIndex) => slotIndex !== index))

  const validate = () => {
    const found = {}
    if (!name.trim()) found.name = 'Class name is required'
    if (!teacherId) found.teacherId = 'Select a teacher'
    if (subjects.length === 0) found.subjects = 'Add at least one subject'
    const slotsAreValid = schedule.every(
      (slot) => subjects.includes(slot.subject) && slot.end > slot.start,
    )
    if (!slotsAreValid) {
      found.schedule = 'Each schedule row needs a subject from the list above and an end time after the start time'
    }
    return found
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    const found = validate()
    setErrors(found)
    if (Object.keys(found).length > 0) return
    onSubmit({ name: name.trim(), teacherId, subjects, schedule })
  }

  return (
    <Modal title={isEditing ? 'Edit class' : 'Add class'} onClose={onClose} isWide>
      <form onSubmit={handleSubmit} noValidate>
        <div className="form-grid">
          <FormField label="Class name" htmlFor="class-name" error={errors.name}>
            <input
              id="class-name"
              className="input"
              value={name}
              onChange={(event) => setName(event.target.value)}
              aria-invalid={Boolean(errors.name)}
              autoFocus
            />
          </FormField>

          <FormField label="Teacher" htmlFor="class-teacher" error={errors.teacherId}>
            <select
              id="class-teacher"
              className="input"
              value={teacherId}
              onChange={(event) => setTeacherId(event.target.value)}
              aria-invalid={Boolean(errors.teacherId)}
            >
              <option value="">Select a teacher</option>
              {teachers.map((teacher) => (
                <option key={teacher.id} value={teacher.id}>
                  {teacher.name}
                </option>
              ))}
            </select>
          </FormField>
        </div>

        <div style={{ marginTop: 'var(--space-4)' }}>
          <FormField
            label="Subjects"
            htmlFor="class-subjects"
            error={errors.subjects}
            hint="Separate subjects with commas"
          >
            <input
              id="class-subjects"
              className="input"
              value={subjectsText}
              onChange={(event) => setSubjectsText(event.target.value)}
              aria-invalid={Boolean(errors.subjects)}
            />
          </FormField>
        </div>

        <div className="slot-editor">
          <div className="slot-editor__header">
            <strong>Weekly schedule</strong>
            <button type="button" className="button button--secondary" onClick={addSlot}>
              <Plus size={16} /> Add lecture
            </button>
          </div>

          {schedule.map((slot, index) => (
            // Rows have no stable id, so the index is the key
            <div className="slot-row" key={index}>
              <select
                className="input"
                aria-label="Day"
                value={slot.day}
                onChange={(event) => updateSlot(index, 'day', event.target.value)}
              >
                {DAYS.map((day) => (
                  <option key={day} value={day}>
                    {day}
                  </option>
                ))}
              </select>
              <input
                type="time"
                className="input"
                aria-label="Start time"
                value={slot.start}
                onChange={(event) => updateSlot(index, 'start', event.target.value)}
              />
              <input
                type="time"
                className="input"
                aria-label="End time"
                value={slot.end}
                onChange={(event) => updateSlot(index, 'end', event.target.value)}
              />
              <select
                className="input"
                aria-label="Subject"
                value={slot.subject}
                onChange={(event) => updateSlot(index, 'subject', event.target.value)}
              >
                <option value="">Subject</option>
                {subjects.map((subject) => (
                  <option key={subject} value={subject}>
                    {subject}
                  </option>
                ))}
              </select>
              <button
                type="button"
                className="icon-button icon-button--danger"
                aria-label="Remove lecture"
                onClick={() => removeSlot(index)}
              >
                <Trash2 size={17} />
              </button>
            </div>
          ))}

          {errors.schedule && (
            <p className="form-field__error" role="alert">
              {errors.schedule}
            </p>
          )}
        </div>

        <div className="modal__actions">
          <button type="button" className="button button--secondary" onClick={onClose}>
            Cancel
          </button>
          <button type="submit" className="button button--primary">
            {isEditing ? 'Save changes' : 'Add class'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
