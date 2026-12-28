import { useEffect, useId, useRef, type FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { Notice } from '../components/Notice'
import { Steps } from '../components/Steps'
import { TextField } from '../components/TextField'
import { MESSAGE_LIMIT } from '../config'
import { approveDraft, editDraft, reviewDraft, useDraft } from '../draft'
import { countBytes } from '../messageRules'
import { SENDER_STEPS } from '../senderSteps'

/** Write a message. "Continue" approves exactly this text and makes the image. */
export function NewMessagePage() {
  const draft = useDraft()
  const navigate = useNavigate()
  const onPage = useRef(false)

  useEffect(() => {
    onPage.current = true
    window.scrollTo(0, 0)
    return () => {
      onPage.current = false
    }
  }, [])

  async function approve(event: FormEvent) {
    event.preventDefault()
    const ready = reviewDraft() && (await approveDraft())
    if (!onPage.current) return // the user went to another page while waiting
    if (ready) navigate('/new/image')
    else focusFirstError()
  }

  return (
    <main className="page">
      <Steps names={SENDER_STEPS} current={1} />
      <div className="open-page open-page-compose">
        <form className="card" method="post" onSubmit={approve} autoComplete="off" noValidate>
          <div>
            <h1>Legal message</h1>
            <p className="soft">
              Type or paste the confidential message. The receiver sees nothing until you send.
            </p>
          </div>
          <fieldset className="compose-fields" disabled={draft.busy !== null}>
            <div className="compose-row">
              <TextField
                label="Receiver's email"
                type="email"
                autoComplete="off"
                value={draft.email}
                onChange={(value) => editDraft('email', value)}
                error={draft.errors.email}
              />
              <TextField
                label="Case number (optional)"
                autoComplete="off"
                value={draft.caseNumber}
                onChange={(value) => editDraft('caseNumber', value)}
                error={draft.errors.caseNumber}
                warning="Do not write client names here. The case number is not encrypted."
              />
            </div>
            <MessageField value={draft.message} error={draft.errors.message} />
            <div className="compose-end">
              <SpaceUsed message={draft.message} />
              <button className="button">
                {draft.busy === 'image' ? 'Creating your image...' : 'Continue'}
              </button>
            </div>
            {draft.errors.form && <Notice kind="error">{draft.errors.form}</Notice>}
          </fieldset>
        </form>
      </div>
    </main>
  )
}

function focusFirstError() {
  // Wait until the page shows the error.
  requestAnimationFrame(() => document.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus())
}

/** No form history and no spell check: both can save the text or send it to another server. */
function MessageField({ value, error }: { value: string; error?: string }) {
  const id = useId()
  return (
    <div className="field">
      <label htmlFor={id}>Message</label>
      <textarea
        id={id}
        dir="auto"
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        value={value}
        onChange={(event) => editDraft('message', event.target.value)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? `${id}-help` : undefined}
      />
      {error && (
        <span id={`${id}-help`} className="field-error" role="alert">
          {error}
        </span>
      )}
    </div>
  )
}

function SpaceUsed({ message }: { message: string }) {
  const bytes = countBytes(message)
  const tooLong = bytes > MESSAGE_LIMIT
  return (
    <div className={tooLong ? 'space space-full' : 'space'}>
      <p className={tooLong ? 'field-error' : 'soft'}>
        Space used: {bytes.toLocaleString('en')} of {MESSAGE_LIMIT.toLocaleString('en')} bytes
        {tooLong && '. The message is too long.'}
      </p>
      <div className="space-bar" aria-hidden="true">
        <div style={{ width: `${Math.min(100, (bytes / MESSAGE_LIMIT) * 100)}%` }} />
      </div>
    </div>
  )
}
