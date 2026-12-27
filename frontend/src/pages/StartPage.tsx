import { Link } from 'react-router'
import { HiddenMessageScene } from '../components/HiddenMessageScene'
import { StartHeader } from '../components/StartHeader'

/** The first page for users who are not logged in. */
export function StartPage() {
  return (
    <>
      <StartHeader />
      <main className="start">
        <p className="start-small">Private messages for lawyers</p>
        <h1>Your message, hidden inside an ordinary photo</h1>
        <Link className="button start-button" to="/login">
          Open LexSecure
        </Link>
        <div className="start-frame">
          <HiddenMessageScene />
        </div>
      </main>
    </>
  )
}
