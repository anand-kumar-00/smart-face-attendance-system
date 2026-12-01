import api from './api'

export async function registerFace(studentId, imageData, consent = false) {
  const { data } = await api.post('/faces/register', {
    student_id: studentId,
    image_data: imageData,
    consent,
  })
  return data
}

export async function recognizeFaces(imageData) {
  const { data } = await api.post('/faces/recognize', { image_data: imageData })
  return data
}

export async function deleteFace(studentId) {
  await api.delete(`/faces/${encodeURIComponent(studentId)}`)
}
