import type { ReactNode } from 'react'
import { Landscape } from './Landscape'

/** Login and register: the drawing on the left, the form on the right. */
export function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="auth">
      <div className="auth-art">
        <Landscape />
        <div className="auth-text">
          <p>It looks like a photo.</p>
          <p>Only the key shows the message.</p>
        </div>
      </div>
      <main className="auth-form">
        <div className="auth-brand">
          <img className="logo" src="/logo.svg" alt="" />
          <span className="brand">LexSecure</span>
          <span className="soft">Secure legal messaging</span>
        </div>
        {children}
      </main>
    </div>
  )
}
