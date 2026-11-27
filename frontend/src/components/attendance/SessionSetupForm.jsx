import FormField from '../common/FormField'

/** setup: { classId, subject, lecture }. onChange(field, value). */
export default function SessionSetupForm({
  classes,
  subjectOptions,
  lectureOptions,
  setup,
  onChange,
  disabled,
}) {
  return (
    <div className="setup-grid">
      <FormField label="Class" htmlFor="setup-class">
        <select
          id="setup-class"
          className="input"
          value={setup.classId}
          disabled={disabled}
          onChange={(event) => onChange('classId', event.target.value)}
        >
          <option value="">Select a class</option>
          {classes.map((classItem) => (
            <option key={classItem.id} value={classItem.id}>
              {classItem.name}
            </option>
          ))}
        </select>
      </FormField>

      <FormField label="Subject" htmlFor="setup-subject">
        <select
          id="setup-subject"
          className="input"
          value={setup.subject}
          disabled={disabled || !setup.classId}
          onChange={(event) => onChange('subject', event.target.value)}
        >
          <option value="">Select a subject</option>
          {subjectOptions.map((subject) => (
            <option key={subject} value={subject}>
              {subject}
            </option>
          ))}
        </select>
      </FormField>

      <FormField label="Lecture" htmlFor="setup-lecture">
        <select
          id="setup-lecture"
          className="input"
          value={setup.lecture}
          disabled={disabled || !setup.subject}
          onChange={(event) => onChange('lecture', event.target.value)}
        >
          <option value="">Select a lecture</option>
          {lectureOptions.map((lecture) => (
            <option key={lecture} value={lecture}>
              {lecture}
            </option>
          ))}
        </select>
      </FormField>
    </div>
  )
}
