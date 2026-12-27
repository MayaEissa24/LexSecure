import { Eye, EyeOff, type LucideIcon } from 'lucide-react'
import { useId, useState } from 'react'

type Props = {
  label: string
  value: string
  onChange: (value: string) => void
  icon?: LucideIcon
  /** A password field also gets an eye button that shows the text. */
  type?: 'text' | 'email' | 'password'
  autoComplete?: string
  hint?: string
  error?: string
  /** Always visible, also when there is an error. */
  warning?: string
}

export function TextField(props: Props) {
  const { label, value, onChange, icon: Icon, type = 'text', autoComplete, hint, error, warning } = props
  const id = useId()
  const [visible, setVisible] = useState(false)
  const eyeLabel = `${visible ? 'Hide' : 'Show'} ${label.toLowerCase()}`
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="field-box">
        {Icon && <Icon className="field-icon" size={16} aria-hidden="true" />}
        <input
          id={id}
          type={visible ? 'text' : type}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          autoComplete={autoComplete}
          aria-invalid={error ? true : undefined}
          aria-describedby={error || hint || warning ? `${id}-help ${id}-warning` : undefined}
        />
        {type === 'password' && (
          <button
            type="button"
            className="eye"
            aria-label={eyeLabel}
            title={eyeLabel}
            onClick={() => setVisible(!visible)}
          >
            {visible ? <EyeOff size={18} /> : <Eye size={18} />}
          </button>
        )}
      </div>
      {error ? (
        <span id={`${id}-help`} className="field-error" role="alert">
          {error}
        </span>
      ) : (
        hint && (
          <span id={`${id}-help`} className="soft">
            {hint}
          </span>
        )
      )}
      {warning && (
        <span id={`${id}-warning`} className="notice notice-warning field-warning">
          {warning}
        </span>
      )}
    </div>
  )
}
