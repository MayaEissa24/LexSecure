import { Link, useParams } from 'react-router'

/** Simple page for now. The real page is the next step of Part 2. */
export function EnterKeyPage() {
  const { messageId } = useParams()
  return (
    <main className="page">
      <section className="card">
        <h1>Enter secret key</h1>
        <p className="soft">This page is the next step of Part 2.</p>
        <Link className="link" to={`/inbox/${messageId}`}>
          Back to inbox
        </Link>
      </section>
    </main>
  )
}
