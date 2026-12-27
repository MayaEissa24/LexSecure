import { useState } from 'react'
import { useDraft } from '../draft'
import { CopyButton } from './CopyButton'

/** The key for the sender. While it is hidden, the page contains only dots. */
export function SecretKey() {
  const { image } = useDraft()
  const [visible, setVisible] = useState(false)
  const [copyFailed, setCopyFailed] = useState(false)
  if (!image) return null
  return (
    <>
      <div className="field">
        <span className="soft">Secret key (share it outside this app)</span>
        {visible ? (
          <code className="secret-key secret-key-shown" dir="ltr">
            {image.key}
          </code>
        ) : (
          <div className="secret-key" role="img" aria-label="The key is hidden">
            {'•'.repeat(32)}
          </div>
        )}
      </div>
      {copyFailed && (
        <p className="field-error" role="alert">
          The key could not be copied. Select the key and copy it.
        </p>
      )}
      <div className="key-buttons">
        <button className="button button-white" type="button" onClick={() => setVisible(!visible)}>
          {visible ? 'Hide key' : 'Show key'}
        </button>
        <CopyButton
          label="Copy key"
          getText={() => image.key}
          onResult={(copied) => {
            setCopyFailed(!copied)
            if (!copied) setVisible(true)
          }}
        />
      </div>
    </>
  )
}
