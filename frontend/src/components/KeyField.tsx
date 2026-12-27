import { useEffect, useState, type RefObject } from 'react'

type Props = {
  input: RefObject<HTMLInputElement | null>
  error: string | null
  readOnly: boolean
}

/** The secret key, shown as dots.
 *
 * This is not a password field, because the browser would offer to save the
 * key. The dots come from styles.css. No form history and no spell check:
 * both can save the text or send it to another server.
 *
 * The key is only in this field, never in React's state, because React keeps
 * old state in memory for a while. The field is emptied when it closes.
 */
export function KeyField({ input, error, readOnly }: Props) {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const field = input.current
    field?.focus({ preventScroll: true })
    return () => {
      if (field) field.value = ''
    }
  }, [input])

  return (
    <div className="field key-field">
      <label htmlFor="secret-key">Secret key</label>
      <input
        id="secret-key"
        ref={input}
        className={visible ? undefined : 'dots'}
        type="text"
        dir="ltr"
        autoComplete="off"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        readOnly={readOnly}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? 'secret-key-error' : undefined}
      />
      {error && (
        <span id="secret-key-error" className="field-error" role="alert">
          {error}
        </span>
      )}
      <button className="link show-key" type="button" onClick={() => setVisible(!visible)}>
        {visible ? 'Hide key' : 'Show key'}
      </button>
    </div>
  )
}
