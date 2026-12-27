import { useEffect, useState } from 'react'

const COPIED_TIME = 3000 // milliseconds

type Props = {
  label: string
  /** A function, so that a secret text is not kept in the button. */
  getText: () => string
  onResult: (copied: boolean) => void
}

/** Shows "Copied" for a few seconds. */
export function CopyButton({ label, getText, onResult }: Props) {
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!copied) return
    const timer = setTimeout(() => setCopied(false), COPIED_TIME)
    return () => clearTimeout(timer)
  }, [copied])

  async function copy() {
    let worked = true
    try {
      await navigator.clipboard.writeText(getText())
    } catch {
      worked = false
    }
    setCopied(worked)
    onResult(worked)
  }

  return (
    <button className="button button-white" type="button" onClick={copy}>
      <span aria-live="polite">{copied ? 'Copied' : label}</span>
    </button>
  )
}
