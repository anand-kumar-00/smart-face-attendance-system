import { Route, Routes } from 'react-router-dom'

import AppLayout from '../components/layout/AppLayout'
import Attendance from '../pages/Attendance'
import Classes from '../pages/Classes'
import Dashboard from '../pages/Dashboard'
import Login from '../pages/Login'
import NotFound from '../pages/NotFound'
import Reports from '../pages/Reports'
import Settings from '../pages/Settings'
import StudentProfile from '../pages/StudentProfile'
import Students from '../pages/Students'

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route element={<AppLayout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/attendance" element={<Attendance />} />
        <Route path="/students" element={<Students />} />
        <Route path="/students/:studentId" element={<StudentProfile />} />
        <Route path="/classes" element={<Classes />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
