import api from './api'

const attendanceApi = {
  async listStudents() {
    const { data } = await api.get('/attendance/students')
    return data
  },
  async createStudent(values) {
    const { data } = await api.post('/attendance/students', values)
    return data
  },
  async updateStudent(id, values) {
    const { data } = await api.put(`/attendance/students/${encodeURIComponent(id)}`, values)
    return data
  },
  async setFaceRegistered(id, faceRegistered) {
    const { data } = await api.patch(`/attendance/students/${encodeURIComponent(id)}/face`, {
      faceRegistered,
    })
    return data
  },
  async deleteStudent(id) {
    await api.delete(`/attendance/students/${encodeURIComponent(id)}`)
  },
  async deleteMyBiometricData() {
    await api.delete('/faces/my-data')
  },
  async listClasses() {
    const { data } = await api.get('/attendance/classes')
    return data
  },
  async createClass(values) {
    const { data } = await api.post('/attendance/classes', values)
    return data
  },
  async updateClass(id, values) {
    const { data } = await api.put(`/attendance/classes/${encodeURIComponent(id)}`, values)
    return data
  },
  async deleteClass(id) {
    await api.delete(`/attendance/classes/${encodeURIComponent(id)}`)
  },
  async listSessions() {
    const { data } = await api.get('/attendance/sessions')
    return data
  },
  async createSession(values) {
    const { data } = await api.post('/attendance/sessions', values)
    return data
  },
  async updateSession(id, values) {
    const { data } = await api.put(`/attendance/sessions/${encodeURIComponent(id)}`, values)
    return data
  },
  async deleteSession(id) {
    await api.delete(`/attendance/sessions/${encodeURIComponent(id)}`)
  },
  async migrateLocalStorage(payload) {
    const { data } = await api.post('/attendance/migrate-local-storage', payload)
    return data
  },
}

export default attendanceApi
