import { useEffect, useRef } from 'react'
import { Link, Navigate, useNavigate } from 'react-router'
import { DetectorBars, ShapExplanation } from '../components/CheckResults'
import { Notice } from '../components/Notice'
import { Steps } from '../components/Steps'
import { TwoPhotos } from '../components/TwoPhotos'
import { checkDraft, makeImage, sendDraft, tickKeyCopied, useDraft } from '../draft'
import { percentages } from '../percentages'
import { SENDER_STEPS } from '../senderSteps'

/** The result of the detector and SHAP. The sender decides: send, or make a new image. */
export function VerifyPage() {
  const draft = useDraft()
  const navigate = useNavigate()
  const onPage = useRef(false)

  useEffect(() => {
    onPage.current = true
    window.scrollTo(0, 0)
    checkDraft()
    return () => {
      onPage.current = false
    }
  }, [])

  const { image, detector, shap, errors } = draft
  if (!image) return <Navigate to={draft.sent ? '/new/sent' : '/new'} replace />
  if (draft.imageIsOld) return <Navigate to="/new" replace />
  const busy = draft.busy !== null

  async function regenerate() {
    const ready = await makeImage()
    if (!onPage.current) return
    const { email, caseNumber, message } = draft.errors
    if (ready) navigate('/new/image') // with the note that the old key no longer works
    else if (email || caseNumber || message) navigate('/new')
  }

  return (
    <main className="page">
      <Steps names={SENDER_STEPS} current={3} />
      <div className="open-page open-page-result">
        <section className="card">
          <div className="result-top">
            <h1>Detector check</h1>
            {typeof detector === 'object' && detector && (
              <span className="label">
                {detector.label === 'stego'
                  ? `Leans Stego, ${percentages(detector.stego_probability).stego}%`
                  : `Leans Cover, ${percentages(detector.stego_probability).cover}%`}
              </span>
            )}
          </div>
          <p className="soft">
            The detector guesses whether an image is a plain cover or carries a hidden payload.
          </p>
          <TwoPhotos image={image} />
          {detector === 'failed' ? (
            <Notice kind="warning">
              The detector could not check this image. You can still send the message.
            </Notice>
          ) : typeof detector === 'object' && detector ? (
            <DetectorBars result={detector} />
          ) : (
            <Checking />
          )}
          <div className="card-buttons">
            <button className="button button-white" type="button" onClick={() => navigate('/new/image')} disabled={busy}>
              Back
            </button>
            <button className="button button-white" type="button" onClick={regenerate} disabled={busy}>
              {draft.busy === 'image' ? 'Creating your image...' : 'Regenerate'}
            </button>
          </div>
        </section>

        <section className="card">
          <div>
            <h2>SHAP explanation</h2>
            <p className="soft">Which image regions pushed the detector towards its prediction.</p>
          </div>
          {shap === 'failed' ? (
            <Notice kind="warning">
              SHAP could not explain this image. You can still send the message.
            </Notice>
          ) : typeof shap === 'object' && shap ? (
            <ShapExplanation result={shap} />
          ) : (
            <Checking />
          )}
          <div className="send">
            <label className="tick">
              <input
                type="checkbox"
                checked={draft.keyCopied}
                onChange={(event) => tickKeyCopied(event.target.checked)}
                disabled={busy}
                aria-invalid={draft.boxMissing ? true : undefined}
              />
              I copied the key. It can't be shown again after sending.
            </label>
            {draft.boxMissing && (
              <p className="field-error" role="alert">
                Copy the key first, then tick the box.{' '}
                <Link className="link" to="/new/image">
                  Go to the key
                </Link>
              </p>
            )}
            {errors.form && <Notice kind="error">{errors.form}</Notice>}
            <div className="card-buttons">
              <p className="soft">
                Delivered through the backend communication system. The key never travels with the
                image.
              </p>
              <button className="button" type="button" onClick={sendDraft} disabled={busy}>
                {draft.busy === 'sending' ? 'Please wait...' : 'Send securely'}
              </button>
            </div>
          </div>
        </section>
      </div>
    </main>
  )
}

function Checking() {
  return (
    <p className="soft checking" role="status">
      Checking the image...
    </p>
  )
}
