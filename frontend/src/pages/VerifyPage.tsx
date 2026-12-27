import { Link, Navigate } from 'react-router'
import { useDraft } from '../draft'

/** Simple page for now. The real page is the next step of Part 3. */
export function VerifyPage() {
  const { image, imageIsOld } = useDraft()
  if (!image || imageIsOld) return <Navigate to="/new" replace />
  return (
    <main className="page">
      <section className="card">
        <h1>Verify</h1>
        <p className="soft">This page is the next step of Part 3. Nothing was sent.</p>
        <Link className="link" to="/new/image">
          Back
        </Link>
      </section>
    </main>
  )
}
