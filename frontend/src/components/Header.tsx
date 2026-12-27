import { Inbox, LogOut, SquarePen } from 'lucide-react'
import { NavLink } from 'react-router'
import { useAuth } from '../auth/AuthContext'

export function Header() {
  const { user, logout } = useAuth()
  if (!user) return null
  return (
    <header className="header">
      <img className="logo" src="/logo.svg" alt="" />
      <span className="brand">LexSecure</span>
      <span className="soft">Secure legal messaging</span>
      <nav>
        <NavLink to="/new">
          <SquarePen size={16} aria-hidden="true" />
          New message
        </NavLink>
        <NavLink to="/inbox">
          <Inbox size={16} aria-hidden="true" />
          Inbox
        </NavLink>
        <button type="button" onClick={logout}>
          <LogOut size={16} aria-hidden="true" />
          Log out
        </button>
      </nav>
      <span className="label name-label" title={user.full_name}>
        {user.full_name}
      </span>
      <span className="avatar" aria-hidden="true">
        {[...user.full_name][0].toUpperCase()}
      </span>
    </header>
  )
}
