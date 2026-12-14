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
  async verifyLocation({ classId, latitude, longitude, accuracy, timestamp }) {
    const { data } = await api.post('/attendance/location-verifications', {
      class_id: classId,
      latitude,
      longitude,
      accuracy_meters: accuracy,
      timestamp,
    })
    return data
  },
  async startActiveSession({ classId, subject, lecture, date, startTime, scheduleKey, verificationProof }) {
    const { data } = await api.post('/attendance/active-sessions', {
      class_id: classId,
      subject,
      lecture,
      date,
      start_time: startTime,
      schedule_key: scheduleKey || null,
      verification_proof: verificationProof,
    })
    return data
  },
  async reverifyActiveSession(activeSessionId, verificationProof) {
    const { data } = await api.post(`/attendance/active-sessions/${encodeURIComponent(activeSessionId)}/verify`, null, {
      params: { verification_proof: verificationProof },
    })
    return data
  },
  async listLocations() {
    const { data } = await api.get('/admin/locations')
    return data
  },
  async createLocation(values) {
    const { data } = await api.post('/admin/locations', values)
    return data
  },
  async updateLocation(id, values) {
    const { data } = await api.put(`/admin/locations/${encodeURIComponent(id)}`, values)
    return data
  },
  async setLocationActive(id, active) {
    const { data } = await api.patch(`/admin/locations/${encodeURIComponent(id)}/active`, null, { params: { active } })
    return data
  },
  async deleteLocation(id) {
    await api.delete(`/admin/locations/${encodeURIComponent(id)}`)
  },
  async listLocationAudit(id) {
    const { data } = await api.get(`/admin/locations/${encodeURIComponent(id)}/audit`)
    return data
  },
  async listAssignableClasses() {
    const { data } = await api.get('/admin/classes')
    return data
  },
  async assignClassLocation(classId, ownerId, locationId) {
    const { data } = await api.put(`/admin/classes/${encodeURIComponent(classId)}/location`, {
      owner_id: ownerId,
      location_id: locationId,
    })
    return data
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
