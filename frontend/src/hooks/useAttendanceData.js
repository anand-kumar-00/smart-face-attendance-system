import { useContext } from 'react'

import { AttendanceDataContext } from '../context/AttendanceDataContext'

export default function useAttendanceData() {
  const data = useContext(AttendanceDataContext)
  if (!data) throw new Error('useAttendanceData must be used inside <AttendanceDataProvider>')
  return data
}
