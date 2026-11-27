import { Camera, RefreshCw, ScanFace } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { EMAIL_PATTERN } from '../../utils/validation'
import FormField from '../common/FormField'
import Modal from '../common/Modal'
import { captureFaceFrame } from '../../utils/faceImage'

/** Pass `student` to edit, or leave it out to add. Mount it only while the form is open. */
export default function StudentFormModal({ student, classes, onSubmit, onClose, registerFace = false }) {
  const isEditing = Boolean(student)
  const videoRef = useRef(null)
  const streamRef = useRef(null)
  const mountedRef = useRef(false)
  const cameraRequestRef = useRef(0)
  const [values, setValues] = useState({
    name: student?.name ?? '',
    email: student?.email ?? '',
    classId: student?.classId ?? '',
    rollNumber: student?.rollNumber ?? '',
  })
  const [errors, setErrors] = useState({})
  const [wantsFaceRegistration, setWantsFaceRegistration] = useState(registerFace)
  const [faceConsent, setFaceConsent] = useState(false)
  const [faceImage, setFaceImage] = useState('')
  const [faceImageError, setFaceImageError] = useState('')
  const [cameraActive, setCameraActive] = useState(false)
  const [startingCamera, setStartingCamera] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
      cameraRequestRef.current += 1
      streamRef.current?.getTracks().forEach((track) => track.stop())
    }
  }, [])

  const stopCamera = () => {
    cameraRequestRef.current += 1
    streamRef.current?.getTracks().forEach((track) => track.stop())
    streamRef.current = null
    setCameraActive(false)
    setStartingCamera(false)
  }

  const handleChange = (event) => {
    const { name, value } = event.target
    setValues((current) => ({ ...current, [name]: value }))
  }

  const validate = () => {
    const found = {}
    if (!values.name.trim()) found.name = 'Name is required'
    if (!EMAIL_PATTERN.test(values.email.trim())) found.email = 'Enter a valid email address'
    if (!values.classId) found.classId = 'Select a class'
    if (!values.rollNumber.trim()) found.rollNumber = 'Roll number is required'
    return found
  }

  const handleStartCamera = async () => {
    if (!navigator.mediaDevices?.getUserMedia) {
      setFaceImageError('Camera access requires HTTPS or localhost in a supported browser')
      return
    }

    setStartingCamera(true)
    setFaceImageError('')
    stopCamera()
    const requestId = cameraRequestRef.current
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 960 } },
      })
      if (!mountedRef.current || requestId !== cameraRequestRef.current) {
        stream.getTracks().forEach((track) => track.stop())
        return
      }

      streamRef.current = stream
      videoRef.current.srcObject = stream
      await videoRef.current.play()
      if (mountedRef.current && requestId === cameraRequestRef.current) {
        setCameraActive(true)
      } else {
        stream.getTracks().forEach((track) => track.stop())
      }
    } catch (error) {
      if (requestId === cameraRequestRef.current) {
        streamRef.current?.getTracks().forEach((track) => track.stop())
        streamRef.current = null
        setFaceImageError(
          error.name === 'NotAllowedError'
            ? 'Allow camera access in your browser to register this face'
            : 'Could not start the camera. Check that it is connected and try again',
        )
      }
    } finally {
      if (mountedRef.current && requestId === cameraRequestRef.current) {
        setStartingCamera(false)
      }
    }
  }

  const handleCaptureFace = () => {
    try {
      setFaceImage(captureFaceFrame(videoRef.current))
      setErrors((current) => ({ ...current, face: '' }))
      setFaceImageError('')
      stopCamera()
    } catch (error) {
      setFaceImageError(error.message)
    }
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    const found = validate()
    if (wantsFaceRegistration && !faceConsent) {
      found.faceConsent = 'Confirm that the student has agreed to face processing'
    }
    if (wantsFaceRegistration && !faceImage) {
      found.face = 'Capture a face photo or turn off face registration'
    }
    setErrors(found)
    if (Object.keys(found).length > 0) return

    setSubmitting(true)
    try {
      await onSubmit({
        name: values.name.trim(),
        email: values.email.trim().toLowerCase(),
        classId: values.classId,
        rollNumber: values.rollNumber.trim(),
        faceImage: wantsFaceRegistration ? faceImage : '',
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <Modal title={isEditing ? 'Edit student' : 'Add student'} onClose={onClose}>
      <form onSubmit={handleSubmit} noValidate>
        <div className="form-grid">
          <FormField label="Full name" htmlFor="student-name" error={errors.name}>
            <input
              id="student-name"
              name="name"
              className="input"
              value={values.name}
              onChange={handleChange}
              aria-invalid={Boolean(errors.name)}
              autoFocus
            />
          </FormField>

          <FormField label="Email" htmlFor="student-email" error={errors.email}>
            <input
              id="student-email"
              name="email"
              type="email"
              className="input"
              value={values.email}
              onChange={handleChange}
              aria-invalid={Boolean(errors.email)}
            />
          </FormField>

          <FormField label="Class" htmlFor="student-class" error={errors.classId}>
            <select
              id="student-class"
              name="classId"
              className="input"
              value={values.classId}
              onChange={handleChange}
              aria-invalid={Boolean(errors.classId)}
            >
              <option value="">Select a class</option>
              {classes.map((classItem) => (
                <option key={classItem.id} value={classItem.id}>
                  {classItem.name}
                </option>
              ))}
            </select>
          </FormField>

          <FormField label="Roll number" htmlFor="student-roll" error={errors.rollNumber}>
            <input
              id="student-roll"
              name="rollNumber"
              className="input"
              value={values.rollNumber}
              onChange={handleChange}
              aria-invalid={Boolean(errors.rollNumber)}
            />
          </FormField>
        </div>

        <div className="face-registration">
          <label className="face-registration__toggle">
            <input
              type="checkbox"
              checked={wantsFaceRegistration}
              onChange={(event) => {
                setWantsFaceRegistration(event.target.checked)
                setErrors((current) => ({ ...current, face: '' }))
                if (!event.target.checked) {
                  stopCamera()
                  setFaceImage('')
                  setFaceImageError('')
                }
              }}
            />
            <ScanFace size={16} />
            Register a face for attendance
          </label>
          {wantsFaceRegistration && (
            <div className="face-registration__capture">
              <label className="face-registration__consent">
                <input
                  type="checkbox"
                  checked={faceConsent}
                  onChange={(event) => {
                    setFaceConsent(event.target.checked)
                    setErrors((current) => ({ ...current, faceConsent: '' }))
                  }}
                  aria-invalid={Boolean(errors.faceConsent)}
                />
                The student has agreed to face processing for attendance.
              </label>
              {errors.faceConsent && <p className="form-field__error" role="alert">{errors.faceConsent}</p>}
              <p className="form-field__hint">
                Capture one clear, front-facing photo in good lighting. The backend stores only a
                normalised face template locally; it does not keep the original photo.
              </p>
              <div className="face-registration__camera">
                {!faceImage && !cameraActive && (
                  <div className="face-registration__camera-placeholder">
                    <Camera size={28} />
                    <span>Camera preview will appear here</span>
                  </div>
                )}
                <video
                  ref={videoRef}
                  className="face-registration__video"
                  autoPlay
                  playsInline
                  muted
                  hidden={Boolean(faceImage) || !cameraActive}
                />
              </div>
              <div className="face-registration__camera-actions">
                {cameraActive ? (
                  <button
                    type="button"
                    className="button button--primary"
                    onClick={handleCaptureFace}
                    disabled={submitting}
                  >
                    <Camera size={16} /> Capture face
                  </button>
                ) : (
                  <button
                    type="button"
                    className="button button--secondary"
                    onClick={handleStartCamera}
                    disabled={startingCamera || submitting}
                  >
                    <Camera size={16} />
                    {startingCamera
                      ? 'Starting camera…'
                      : faceImage
                        ? 'Retake photo'
                        : 'Start camera'}
                  </button>
                )}
              </div>
              {(errors.face || faceImageError) && (
                <p className="form-field__error" role="alert">{errors.face || faceImageError}</p>
              )}
              {faceImage && (
                <img
                  className="face-registration__preview"
                  src={faceImage}
                  alt="Face photo preview"
                />
              )}
            </div>
          )}
        </div>

        <div className="modal__actions">
          <button
            type="button"
            className="button button--secondary"
            onClick={onClose}
            disabled={submitting}
          >
            Cancel
          </button>
          <button
            type="submit"
            className="button button--primary"
            disabled={startingCamera || submitting}
          >
            {submitting ? 'Saving…' : isEditing ? 'Save changes' : 'Add student'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
