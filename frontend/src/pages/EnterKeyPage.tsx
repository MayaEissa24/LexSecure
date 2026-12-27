import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Navigate, useParams } from 'react-router'
import { openMessage, type InboxMessage } from '../api/messages'
import { KeyField } from '../components/KeyField'
import { Notice } from '../components/Notice'
import {
  AuthenticationError,
  BackToInbox,
  DamagedImage,
  RecoveredMessage,
} from '../components/OpenResults'
import { ReceivedImage } from '../components/ReceivedImage'
import { Steps } from '../components/Steps'
import { checkKey, cleanKey, explainOpenError } from '../secretKey'
import { useInbox } from './useInbox'

const STEPS = ['Image received', 'Enter secret key', 'Decode and decrypt']

/** Enter the key, then see the message or an error. */
export function EnterKeyPage() {
  const { messageId } = useParams()
  const { messages, error } = useInbox()
  const message = messages?.find((item) => String(item.id) === messageId)

  useEffect(() => {
    window.scrollTo(0, 0) // the braces matter: new browsers return a promise here
  }, [])

  if (messages && !message) return <Navigate to="/inbox" replace />
  return (
    <main className="page">
      {error && <Notice kind="error">{error}</Notice>}
      {!messages && !error && <p className="soft">Please wait...</p>}
      {/* The React key: another message always starts empty. */}
      {message && <OpenMessage key={message.id} message={message} />}
    </main>
  )
}

type Result = { kind: 'opened'; text: string } | { kind: 'authentication' } | { kind: 'damaged' }

/** The key is only in the text field and the message only in this component.
 *  Both go away when the user leaves the page or logs out. */
function OpenMessage({ message }: { message: InboxMessage }) {
  const keyInput = useRef<HTMLInputElement>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Result | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (busy) return
    const cleaned = cleanKey(keyInput.current?.value ?? '')
    const problem = checkKey(cleaned)
    setError(problem)
    if (problem) return
    setBusy(true)
    try {
      setResult({ kind: 'opened', text: await openMessage(message.id, cleaned) })
    } catch (failure) {
      const reason = explainOpenError(failure)
      if (reason.kind === 'field') setError(reason.text)
      else setResult(reason)
    } finally {
      setBusy(false)
    }
  }

  if (!result) {
    return (
      <>
        <Steps names={STEPS} current={2} />
        <div className="open-page">
          <ReceivedImage message={message} states={['Waiting', 'Waiting', 'Waiting']} />
          <form className="card" method="post" onSubmit={submit} noValidate>
            <div>
              <h1>Enter secret key</h1>
              <p className="soft">Use the key the sender gave you outside this app.</p>
            </div>
            <KeyField input={keyInput} error={error} readOnly={busy} />
            <p className="notice notice-info">
              Your key is not saved. A wrong key never reveals partial text.
            </p>
            <div className="card-buttons">
              <BackToInbox />
              <button className="button" disabled={busy}>
                {busy ? 'Please wait...' : 'Decode and decrypt'}
              </button>
            </div>
          </form>
        </div>
      </>
    )
  }

  return (
    <>
      <Steps names={STEPS} current={3} />
      <div className="open-page open-page-result">
        {result.kind === 'opened' && (
          <>
            <ReceivedImage message={message} states={['Done', 'Done', 'Done']} />
            <RecoveredMessage text={result.text} caseNumber={message.case_number} />
          </>
        )}
        {result.kind === 'authentication' && (
          <>
            <ReceivedImage message={message} states={['Done', 'Done', 'Failed']} />
            <AuthenticationError onTryAgain={() => setResult(null)} />
          </>
        )}
        {result.kind === 'damaged' && (
          <>
            <ReceivedImage message={message} />
            <DamagedImage />
          </>
        )}
      </div>
    </>
  )
}
