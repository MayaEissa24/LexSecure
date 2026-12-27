import type { ReactNode } from 'react'
import { Link } from 'react-router'

/** Login and register: the logo and a white card in the center of the dark background. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className="auth">
      <div className="auth-brand">
        <Link to="/" aria-label="LexSecure, start page">
          <img className="logo" src="/logo.svg" alt="" />
          <span className="brand">LexSecure</span>
        </Link>
        <span className="soft">Secure legal messaging</span>
      </div>
      {children}
    </main>
  )
}
