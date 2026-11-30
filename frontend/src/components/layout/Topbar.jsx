import { Menu } from 'lucide-react'

import Avatar from '../common/Avatar'
import useAuth from '../../hooks/useAuth'

export default function Topbar({ onMenuClick }) {
  const { user } = useAuth()
  const name = user?.name || 'Account'
  return (
    <header className="topbar">
      <button
        type="button"
        className="icon-button topbar__menu"
        aria-label="Open navigation menu"
        onClick={onMenuClick}
      >
        <Menu size={22} />
      </button>

      <div className="topbar__user">
        <div className="topbar__identity">
          <p className="topbar__name">{name}</p>
          <p className="topbar__role">{user?.role === 'admin' ? 'Administrator' : 'Staff'}</p>
        </div>
        <Avatar name={name} />
      </div>
    </header>
  )
}
