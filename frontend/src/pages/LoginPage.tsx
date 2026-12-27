import { Lock, Mail } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { useAuth, type LoginReason } from '../auth/AuthContext'
import { checkLogin, explainError, type FormErrors } from '../auth/formErrors'
import { AuthLayout } from '../components/AuthLayout'
import { Notice } from '../components/Notice'
import { TextField } from '../components/TextField'

const REASONS: Record<Exclude<LoginReason, null>, { kind: 'info' | 'success' | 'warning'; text: string }> = {
  refreshed: {
    kind: 'info',
    text: 'Please log in again. For your security, refreshing the page logs you out.',
  },
  expired: { kind: 'warning', text: 'Your login has expired. Please log in again.' },
  created: { kind: 'success', text: 'Account created. Please log in.' },
}

export function LoginPage() {
  const { login, reason } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<FormErrors>({})
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const problems = checkLogin(email, password)
    setErrors(problems)
    if (Object.keys(problems).length) return
    setBusy(true)
    try {
      await login(email.trim(), password)
    } catch (error) {
      setErrors(explainError(error))
      setBusy(false)
    }
  }

  return (
    <AuthLayout>
      <form className="card auth-card" method="post" onSubmit={submit} noValidate>
        <div>
          <h1>Log in</h1>
          <p className="soft">Use your LexSecure account</p>
        </div>
        {errors.form ? (
          <Notice kind="error">{errors.form}</Notice>
        ) : (
          reason && <Notice kind={REASONS[reason].kind}>{REASONS[reason].text}</Notice>
        )}
        <TextField
          label="Email"
          icon={Mail}
          type="email"
          autoComplete="username"
          value={email}
          onChange={setEmail}
          error={errors.email}
        />
        <TextField
          label="Password"
          icon={Lock}
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={setPassword}
          error={errors.password}
        />
        <button className="button" disabled={busy}>
          {busy ? 'Please wait...' : 'Log in'}
        </button>
        <p>
          No account?{' '}
          <Link className="link" to="/register">
            Register
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}
