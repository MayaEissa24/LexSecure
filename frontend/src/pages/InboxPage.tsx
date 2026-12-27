import { useLocation } from 'react-router'
import { Notice } from '../components/Notice'

/** Simple page for now. The real inbox comes in Part 2. */
export function InboxPage() {
  const welcome = useLocation().state?.welcome === true
  return (
    <main className="page">
      {welcome && <Notice kind="success">Welcome to LexSecure</Notice>}
      <section className="card">
        <h1>Inbox</h1>
        <p className="soft">This page comes in Part 2.</p>
      </section>
    </main>
  )
}
