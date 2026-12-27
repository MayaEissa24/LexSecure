import { useEffect, useRef } from 'react'
import { Navigate, useNavigate } from 'react-router'
import { MessageImage } from '../components/MessageImage'
import { Notice } from '../components/Notice'
import { SecretKey } from '../components/SecretKey'
import { Steps } from '../components/Steps'
import { makeImage, useDraft } from '../draft'
import { payloadSize } from '../messageRules'
import { SENDER_STEPS } from '../senderSteps'

/** The new image and its key. Nothing is sent yet. */
export function EncryptPage() {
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

  const { image, busy, errors } = draft
  if (!image || draft.imageIsOld) return <Navigate to="/new" replace />

  async function regenerate() {
    await makeImage()
    // An error next to a field, for example an unknown email, belongs to the first page.
    const { email, caseNumber, message } = draft.errors
    if (onPage.current && (email || caseNumber || message)) navigate('/new')
  }

  const size = payloadSize(draft.message)
  return (
    <main className="page">
      <Steps names={SENDER_STEPS} current={3} />
      <div className="open-page open-page-encrypt">
        <div className="encrypt-left">
          <section className="card">
            <div className="result-top">
              <h1>AES-256-GCM encryption</h1>
              <span className="label label-success">Approved message locked</span>
            </div>
            {draft.keyChanged && (
              <Notice kind="warning">This is a new key. The old key no longer works.</Notice>
            )}
            {/* The React key: a new secret key always starts hidden. */}
            <SecretKey key={image.message_id} />
            <dl className="facts facts-three">
              <Fact name="Algorithm" value="AES-256-GCM" />
              <Fact name="Nonce" value="96-bit, random" />
              <Fact name="Auth tag" value="128-bit" />
            </dl>
          </section>
          <section className="card">
            <h2>Share the key</h2>
            <ul className="advice">
              <li>Give this key to the receiver outside this app, for example by phone or in person.</li>
              <li>Never send the key together with the image.</li>
              <li>The key can't be shown again after sending.</li>
            </ul>
          </section>
        </div>

        <section className="card">
          <div className="result-top">
            <div>
              <h2>GAN-based stego generator</h2>
              <p className="soft">Encrypted payload and cover image go in, a stego image comes out.</p>
            </div>
            {busy ? (
              <span className="label" role="status">
                Creating your image...
              </span>
            ) : (
              <span className="label label-success">Generated</span>
            )}
          </div>
          <div className="two-photos">
            <Photo path={image.original_url} name="Cover" text="Original cover" />
            <Photo path={image.image_url} name="Stego" text="Generated stego image" />
          </div>
          <dl className="facts facts-three">
            <Fact name="Payload" value={`${size.bytes.toLocaleString('en')} B`} />
            <Fact name="Embedding capacity used" value={`${size.percent}%`} />
            <Fact name="Image format" value="PNG, lossless" />
          </dl>
          {errors.form && <Notice kind="error">{errors.form}</Notice>}
          <div className="card-buttons">
            <button className="button button-white" type="button" onClick={() => navigate('/new')} disabled={busy}>
              Back
            </button>
            <div className="card-buttons-end">
              <button className="button button-white" type="button" onClick={regenerate} disabled={busy}>
                Regenerate
              </button>
              <button className="button" type="button" onClick={() => navigate('/new/verify')} disabled={busy}>
                Check detectability
              </button>
            </div>
          </div>
        </section>
      </div>
    </main>
  )
}

function Fact({ name, value }: { name: string; value: string }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  )
}

function Photo({ path, name, text }: { path: string; name: string; text: string }) {
  return (
    <div>
      <figure className="photo">
        <MessageImage path={path} alt={text} />
        <figcaption>{name}</figcaption>
      </figure>
      <p className="soft">{text}</p>
    </div>
  )
}
