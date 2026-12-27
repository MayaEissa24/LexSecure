/** What the receiver sees after "Decode and decrypt". */

import { X } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router'
import { CaseNumber } from './CaseNumber'
import { MessageText } from './MessageText'

const COPIED_TIME = 3000 // milliseconds

export function BackToInbox() {
  return (
    <Link className="button button-white" to="/inbox">
      Back to inbox
    </Link>
  )
}

/** The card gets the keyboard, so a screen reader reads the result. */
function ResultCard({ children }: { children: ReactNode }) {
  const card = useRef<HTMLElement>(null)
  useEffect(() => {
    window.scrollTo(0, 0)
    card.current?.focus({ preventScroll: true })
  }, [])
  return (
    <section className="card result" ref={card} tabIndex={-1} aria-labelledby="result-title">
      {children}
    </section>
  )
}

export function RecoveredMessage({ text, caseNumber }: { text: string; caseNumber: string | null }) {
  const [copy, setCopy] = useState<'copied' | 'failed' | null>(null)

  useEffect(() => {
    if (copy !== 'copied') return
    const timer = setTimeout(() => setCopy(null), COPIED_TIME)
    return () => clearTimeout(timer)
  }, [copy])

  async function copyText() {
    try {
      await navigator.clipboard.writeText(text)
      setCopy('copied')
    } catch {
      setCopy('failed')
    }
  }

  return (
    <ResultCard>
      <div className="result-top">
        <h1 id="result-title">Recovered message</h1>
        <span className="label label-success">Key valid, authentication verified</span>
      </div>
      <div className="recovered">
        <p className="soft">
          {caseNumber ? (
            <>
              Case number <CaseNumber value={caseNumber} />, approved message
            </>
          ) : (
            'Approved message'
          )}
        </p>
        <MessageText text={text} />
      </div>
      {copy === 'failed' && (
        <p className="field-error" role="alert">
          The message could not be copied. Select the text and copy it.
        </p>
      )}
      <div className="card-buttons">
        <BackToInbox />
        <button className="button button-white" type="button" onClick={copyText}>
          <span aria-live="polite">{copy === 'copied' ? 'Copied' : 'Copy message'}</span>
        </button>
      </div>
    </ResultCard>
  )
}

export function AuthenticationError({ onTryAgain }: { onTryAgain: () => void }) {
  return (
    <ResultCard>
      <div className="error-box">
        <span className="check-icon" aria-hidden="true">
          <X size={18} strokeWidth={3} />
        </span>
        <div>
          <h1 id="result-title">Authentication error</h1>
          <p>The key is wrong or the image was changed after it was sent. Nothing was decrypted.</p>
        </div>
      </div>
      <h2 className="soft">What you can do</h2>
      <ul className="advice">
        <li>Check the key for typing mistakes and extra spaces.</li>
        <li>Ask the sender to confirm the key through a separate channel.</li>
        <li>
          If the key is correct, ask the sender to resend the image. It may have been altered or
          recompressed in transit.
        </li>
      </ul>
      <div className="card-buttons">
        <BackToInbox />
        <button className="button" type="button" onClick={onTryAgain}>
          Try another key
        </button>
      </div>
    </ResultCard>
  )
}

/** The key does not matter here, so this page says nothing about it. */
export function DamagedImage() {
  return (
    <ResultCard>
      <div className="error-box">
        <span className="check-icon" aria-hidden="true">
          <X size={18} strokeWidth={3} />
        </span>
        <h1 id="result-title">The image could not be read</h1>
        <span className="label">Failed</span>
      </div>
      <p className="advice-box">Ask the sender to send the message again.</p>
      <div className="card-buttons">
        <BackToInbox />
      </div>
    </ResultCard>
  )
}
