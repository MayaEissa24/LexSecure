import { useEffect, useState } from 'react'
import { getImage } from '../api/messages'

type Props = { path: string; alt: string }

/** The square image of a message. */
export function MessageImage({ path, alt }: Props) {
  const [address, setAddress] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  useEffect(() => {
    let active = true
    setAddress(null)
    setFailed(false)
    getImage(path).then(
      (value) => active && setAddress(value),
      () => active && setFailed(true),
    )
    return () => {
      active = false
    }
  }, [path])

  return (
    <span className="message-image">
      {address && <img src={address} alt={alt} />}
      {failed && alt && <span role="status">The image can't be shown.</span>}
    </span>
  )
}
