import { Menu } from 'lucide-react'

import Avatar from '../common/Avatar'

export default function Topbar({ onMenuClick }) {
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
          <p className="topbar__name">Demo Teacher</p>
          <p className="topbar__role">Teacher</p>
        </div>
        <Avatar name="Demo Teacher" />
      </div>
    </header>
  )
}
