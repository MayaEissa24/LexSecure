import { Check } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { Link, Navigate } from 'react-router'
import { CaseNumber } from '../components/CaseNumber'
import { Fact } from '../components/Fact'
import { MessageImage } from '../components/MessageImage'
import { Steps } from '../components/Steps'
import { longDate } from '../dates'
import { useDraft } from '../draft'
import { SENDER_STEPS } from '../senderSteps'

/** The message is delivered. The text and the key are already deleted here. */
export function SentPage() {
  const { sent } = useDraft()
  const card = useRef<HTMLElement>(null)

  useEffect(() => {
    window.scrollTo(0, 0)
    card.current?.focus({ preventScroll: true }) // a screen reader reads the result
  }, [])

  if (!sent) return <Navigate to="/new" replace />
  return (
    <main className="page">
      <Steps names={SENDER_STEPS} current={SENDER_STEPS.length + 1} />
      <section className="card result sent" ref={card} tabIndex={-1} aria-labelledby="sent-title">
        <span className="sent-icon" aria-hidden="true">
          <Check size={28} strokeWidth={3} />
        </span>
        <div className="sent-title">
          <h1 id="sent-title">Message sent</h1>
          <span className="label label-success">Sent</span>
        </div>
        <p>The receiver can now see the image in their inbox.</p>
        <figure className="photo">
          <MessageImage path={sent.imageUrl} alt="Sent image" />
        </figure>
        <dl className="facts facts-sent">
          <Fact name="Receiver" value={sent.receiver} />
          <Fact
            name="Case number"
            value={sent.caseNumber ? <CaseNumber value={sent.caseNumber} /> : 'None'}
          />
          {sent.sentAt && <Fact name="Sent" value={longDate(sent.sentAt)} />}
        </dl>
        <p className="notice notice-warning">
          Remember to give the key to the receiver outside this app. It can't be shown again.
        </p>
        <div className="card-buttons">
          <Link className="button button-white" to="/inbox">
            Go to inbox
          </Link>
          <Link className="button" to="/new">
            New message
          </Link>
        </div>
      </section>
    </main>
  )
}
