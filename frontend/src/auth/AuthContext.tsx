import { createContext, use, useEffect, useMemo, useState, type ReactNode } from 'react'
import * as authApi from '../api/auth'
import type { User } from '../api/auth'
import { setLoginExpiredHandler, setToken } from '../api/client'
import { forgetImages } from '../api/messages'
import { forgetDraft } from '../draft'
import { loginWarning, tokenEndsAt } from './session'

/** Why the login page is shown. */
export type LoginReason = 'refreshed' | 'expired' | 'created' | null

type Session = { user: User; endsAt: number; isNew: boolean }

type Auth = {
  user: User | null
  isNew: boolean
  reason: LoginReason
  login: (email: string, password: string) => Promise<void>
  register: (fullName: string, email: string, password: string) => Promise<void>
  logout: () => void
}

// The only thing saved in the browser tab. It says "yes" and nothing else, so
// that the login page can explain why a refresh logged the user out.
const MARKER = 'lexsecure-was-logged-in'
const wasRefreshed = sessionStorage.getItem(MARKER) !== null
sessionStorage.removeItem(MARKER)

const AuthContext = createContext<Auth | null>(null)

export function useAuth(): Auth {
  const auth = use(AuthContext)
  if (!auth) throw new Error('useAuth needs AuthProvider')
  return auth
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const [reason, setReason] = useState<LoginReason>(wasRefreshed ? 'refreshed' : null)
  const [warning, setWarning] = useState<string | null>(null)

  const actions = useMemo(() => {
    function end(why: LoginReason) {
      setToken(null)
      forgetImages()
      forgetDraft()
      sessionStorage.removeItem(MARKER)
      setWarning(null)
      setReason(why)
      setSession(null)
    }

    async function start(email: string, password: string, isNew: boolean) {
      const token = await authApi.login(email, password)
      setToken(token)
      try {
        const user = await authApi.getMe()
        sessionStorage.setItem(MARKER, 'yes')
        setReason(null)
        setSession({ user, endsAt: tokenEndsAt(token), isNew })
      } catch (error) {
        setToken(null)
        throw error
      }
    }

    return {
      expire: () => end('expired'),
      logout: () => end(null),
      login: (email: string, password: string) => start(email, password, false),
      register: async (fullName: string, email: string, password: string) => {
        await authApi.register(email, fullName, password)
        try {
          await start(email, password, true)
        } catch {
          setReason('created') // the account exists, so the user can log in by hand
        }
      },
    }
  }, [])

  useEffect(() => setLoginExpiredHandler(actions.expire), [actions])

  // Compare with the clock, because a long timer stops while a laptop sleeps.
  useEffect(() => {
    if (!session) return
    const timer = setInterval(() => {
      if (Date.now() >= session.endsAt) actions.expire()
      else setWarning(loginWarning(session.endsAt, Date.now()))
    }, 1000)
    return () => clearInterval(timer)
  }, [session, actions])

  const auth: Auth = {
    user: session?.user ?? null,
    isNew: session?.isNew ?? false,
    reason,
    login: actions.login,
    register: actions.register,
    logout: actions.logout,
  }
  return (
    <AuthContext value={auth}>
      {warning && (
        <p className="notice notice-warning login-warning" role="status">
          {warning}
        </p>
      )}
      {children}
    </AuthContext>
  )
}
