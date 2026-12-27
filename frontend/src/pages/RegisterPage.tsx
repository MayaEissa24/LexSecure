import { Lock, Mail, User } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import { useAuth } from '../auth/AuthContext'
import { checkRegister, explainError, type FormErrors } from '../auth/formErrors'
import { AuthLayout } from '../components/AuthLayout'
import { Notice } from '../components/Notice'
import { TextField } from '../components/TextField'

export function RegisterPage() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<FormErrors>({})
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const problems = checkRegister(fullName, email, password)
    setErrors(problems)
    if (Object.keys(problems).length) return
    setBusy(true)
    try {
      await register(fullName.trim(), email.trim(), password)
      // Normally the user is logged in now. If not, the login page explains it.
      navigate('/login', { replace: true })
    } catch (error) {
      setErrors(explainError(error))
      setBusy(false)
    }
  }

  return (
    <AuthLayout>
      <form className="card auth-card" method="post" onSubmit={submit} noValidate>
        <h1>Create account</h1>
        {errors.form && <Notice kind="error">{errors.form}</Notice>}
        <TextField
          label="Full name"
          icon={User}
          autoComplete="name"
          value={fullName}
          onChange={setFullName}
          error={errors.fullName}
        />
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
          autoComplete="new-password"
          value={password}
          onChange={setPassword}
          hint="At least 8 characters"
          error={errors.password}
        />
        <button className="button" disabled={busy}>
          {busy ? 'Please wait...' : 'Create account'}
        </button>
        <p>
          Already have an account?{' '}
          <Link className="link" to="/login">
            Log in
          </Link>
        </p>
      </form>
    </AuthLayout>
  )
}
