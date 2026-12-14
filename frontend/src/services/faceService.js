import api from './api'

export async function registerFace(studentId, imageData, consent = false) {
  const { data } = await api.post('/faces/register', {
    student_id: studentId,
    image_data: imageData,
    consent,
  })
  return data
}

export async function recognizeFaces(imageData, recognitionSettings, classId, activeSessionId) {
  const { data } = await api.post('/faces/recognize', {
    image_data: imageData,
    class_id: classId,
    active_session_id: activeSessionId,
    similarity_threshold: recognitionSettings?.similarityThreshold ?? 0.35,
    min_face_size: recognitionSettings?.minFaceSize ?? 80,
  })
  return data
}

export async function deleteFace(studentId) {
  await api.delete(`/faces/${encodeURIComponent(studentId)}`)
}
