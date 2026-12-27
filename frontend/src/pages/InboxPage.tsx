import { ArrowLeft, RefreshCw, X } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState, type MouseEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import type { InboxMessage } from '../api/messages'
import { useAuth } from '../auth/AuthContext'
import { CaseNumber } from '../components/CaseNumber'
import { EmptyInbox } from '../components/EmptyInbox'
import { MessageImage } from '../components/MessageImage'
import { Notice } from '../components/Notice'
import { greeting, longDate, shortDate } from '../dates'
import { reducedMotion, useCardMovement } from './useCardMovement'
import { useInbox } from './useInbox'

const FILTERS = ['All', 'New', 'Opened'] as const
type Filter = (typeof FILTERS)[number]

const CLOSE_TIME = 160 // milliseconds, the same as "message-out" in styles.css

export function InboxPage() {
  const welcome = useLocation().state?.welcome === true
  const navigate = useNavigate()
  const { messageId } = useParams()
  const { messages, error, refreshing, refresh } = useInbox()
  const [filter, setFilter] = useState<Filter>('All')
  const [closing, setClosing] = useState(false)

  // Only the address decides which message is open, so a new message or
  // another filter never opens or closes one.
  const open = messages?.find((message) => String(message.id) === messageId)
  const openId = open?.id
  const shown = messages?.filter((message) => filter === 'All' || message.status === filter)
  const list = useCardMovement(open !== undefined)

  const close = useCallback(() => {
    if (reducedMotion()) navigate('/inbox', { replace: true })
    else setClosing(true)
  }, [navigate])

  // First the message fades out, then the cards use the full width again.
  useEffect(() => {
    if (!closing) return
    const timer = setTimeout(() => navigate('/inbox', { replace: true }), CLOSE_TIME)
    return () => clearTimeout(timer)
  }, [closing, navigate])

  useEffect(() => {
    if (openId === undefined) return
    setClosing(false)
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') close()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [openId, close])

  // For the keyboard: go to the message when it opens, and back to its card
  // when it closes.
  const lastOpen = useRef<number | undefined>(undefined)
  useLayoutEffect(() => {
    if (openId !== undefined) {
      if (window.matchMedia('(max-width: 800px)').matches) window.scrollTo(0, 0)
      document.getElementById('open-message')?.focus({ preventScroll: true })
    } else if (lastOpen.current !== undefined) {
      setClosing(false)
      document.getElementById(`card-${lastOpen.current}`)?.focus()
    }
    lastOpen.current = openId
  }, [openId])

  function clickCard(event: MouseEvent, id: number) {
    if (id !== openId || event.ctrlKey || event.metaKey || event.shiftKey) return
    event.preventDefault() // a second click on the open message closes it
    close()
  }

  return (
    <main className="page">
      <div className={open ? 'inbox inbox-open' : 'inbox'}>
        <div className="inbox-main">
          {welcome && <Notice kind="success">Welcome to LexSecure</Notice>}
          <Banner messages={messages} />
          <section aria-labelledby="inbox-title">
            <div className="inbox-tools">
              <h2 id="inbox-title">Inbox</h2>
              <div className="filters" role="group" aria-label="Show messages">
                {FILTERS.map((name) => (
                  <button
                    key={name}
                    type="button"
                    aria-pressed={filter === name}
                    onClick={() => setFilter(name)}
                  >
                    {name}
                  </button>
                ))}
              </div>
              <button className="link refresh" type="button" onClick={refresh} disabled={refreshing}>
                <RefreshCw size={14} aria-hidden="true" />
                Refresh
              </button>
            </div>
            {error && <Notice kind="error">{error}</Notice>}
            {!messages && !error && <p className="soft">Please wait...</p>}
            {messages?.length === 0 && (
              <div className="card inbox-empty">
                <EmptyInbox />
                <p>No messages yet. New messages will appear here.</p>
              </div>
            )}
            {messages && messages.length > 0 && shown?.length === 0 && (
              <p className="card inbox-empty">No {filter.toLowerCase()} messages.</p>
            )}
            <ul className="message-cards" ref={list}>
              {shown?.map((message) => (
                <li key={message.id}>
                  <Link
                    id={`card-${message.id}`}
                    className="message-card"
                    to={`/inbox/${message.id}`}
                    replace={open !== undefined}
                    aria-current={message === open ? 'true' : undefined}
                    onClick={(event) => clickCard(event, message.id)}
                  >
                    <Card message={message} />
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </div>
        {open && <Details key={open.id} message={open} closing={closing} onClose={close} />}
      </div>
    </main>
  )
}

function Banner({ messages }: { messages: InboxMessage[] | null }) {
  const { user } = useAuth()
  const firstName = user?.full_name.trim().split(/\s+/)[0]
  const newCount = messages?.filter((message) => message.status === 'New').length ?? 0
  return (
    <section className="banner">
      <div>
        <h1>
          {greeting()}, <bdi>{firstName}</bdi>
        </h1>
        {messages && (
          <p>
            {newCount === 0
              ? 'You have no new messages'
              : `You have ${newCount} new ${newCount === 1 ? 'message' : 'messages'}`}
          </p>
        )}
      </div>
      <dl>
        <div>
          <dt>New</dt>
          <dd>{messages ? newCount : '-'}</dd>
        </div>
        <div>
          <dt>Opened</dt>
          <dd>{messages ? messages.length - newCount : '-'}</dd>
        </div>
      </dl>
    </section>
  )
}

function Card({ message }: { message: InboxMessage }) {
  return (
    <>
      <MessageImage path={message.image_url} alt="" />
      <span className={message.status === 'New' ? 'label label-new' : 'label'}>
        {message.status}
      </span>
      <span className="message-card-text">
        <strong dir="auto">{message.sender_name}</strong>
        <time className="soft" dateTime={message.sent_at}>
          {shortDate(message.sent_at)}
        </time>
        <span className="soft">
          {message.case_number ? (
            <>
              Case <CaseNumber value={message.case_number} />
            </>
          ) : (
            'No case number'
          )}
        </span>
      </span>
    </>
  )
}

type DetailsProps = { message: InboxMessage; closing: boolean; onClose: () => void }

function Details({ message, closing, onClose }: DetailsProps) {
  return (
    <section
      id="open-message"
      className={closing ? 'card open-message closing' : 'card open-message'}
      aria-labelledby="message-title"
      tabIndex={-1}
    >
      <button className="link message-back" type="button" onClick={onClose}>
        <ArrowLeft size={16} aria-hidden="true" />
        Back to inbox
      </button>
      <div className="message-top">
        <div>
          <h2 id="message-title">
            Image from <bdi>{message.sender_name}</bdi>
          </h2>
          <p className="soft">Received {longDate(message.sent_at)} through the secure channel</p>
          <span className="label">Encrypted payload inside</span>
        </div>
        <button className="message-close" type="button" onClick={onClose}>
          <X size={16} aria-hidden="true" />
          Close
        </button>
      </div>
      <figure className="photo">
        <MessageImage path={message.image_url} alt="Received image" />
        <figcaption>Received image</figcaption>
      </figure>
      <dl className="facts">
        <div>
          <dt>Sender</dt>
          <dd dir="auto">{message.sender_name}</dd>
          <dd className="soft">{message.sender_email}</dd>
        </div>
        <div>
          <dt>Case number</dt>
          <dd>{message.case_number ? <CaseNumber value={message.case_number} /> : 'None'}</dd>
        </div>
        <div>
          <dt>Format</dt>
          <dd>PNG, lossless</dd>
        </div>
      </dl>
      <p className="notice notice-info">
        A message is hidden in this image. You need the secret key the sender shared with you
        separately.
      </p>
      <Link className="button enter-key" to={`/inbox/${message.id}/key`}>
        Enter secret key
      </Link>
    </section>
  )
}
