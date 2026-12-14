import {
  BookOpen,
  CalendarCheck,
  FileText,
  LayoutDashboard,
  LogOut,
  MapPin,
  ScanFace,
  Settings,
  Users,
  X,
} from 'lucide-react'
import { NavLink, useNavigate } from 'react-router-dom'
import useAuth from '../../hooks/useAuth'
import useToast from '../../hooks/useToast'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/attendance', label: 'Attendance', icon: CalendarCheck },
  { to: '/students', label: 'Students', icon: Users },
  { to: '/classes', label: 'Classes', icon: BookOpen },
  { to: '/reports', label: 'Reports', icon: FileText },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export default function Sidebar({ isOpen, onClose }) {
  const { signOut, user } = useAuth()
  const navigate = useNavigate()
  const toast = useToast()
  const openClass = isOpen ? ' is-open' : ''

  return (
    <>
      <div className={`sidebar-overlay${openClass}`} onClick={onClose} aria-hidden="true" />
      <aside className={`sidebar${openClass}`} aria-label="Main navigation">
        <div className="sidebar__brand">
          <span className="sidebar__logo">
            <ScanFace size={22} />
          </span>
          <div>
            <p className="sidebar__title">Smart Attendance</p>
            <p className="sidebar__subtitle">Face recognition</p>
          </div>
          <button
            type="button"
            className="icon-button sidebar__close"
            aria-label="Close navigation menu"
            onClick={onClose}
          >
            <X size={20} />
          </button>
        </div>

        <nav className="sidebar__nav">
          {[...NAV_ITEMS, ...(user?.role === 'admin' ? [{ to: '/admin/locations', label: 'Classroom locations', icon: MapPin }] : [])].map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className="sidebar__link">
              <Icon size={19} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar__footer">
          <button
            type="button"
            className="sidebar__link"
            onClick={async () => {
              try {
                await signOut()
              } catch {
                toast.error('Unable to sign out. Check your connection and try again.')
                return
              }
              navigate('/login', { replace: true })
            }}
          >
            <LogOut size={19} />
            Sign out
          </button>
        </div>
      </aside>
    </>
  )
}
