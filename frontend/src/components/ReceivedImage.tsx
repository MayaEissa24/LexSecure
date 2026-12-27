import { Check, X } from 'lucide-react'
import type { InboxMessage } from '../api/messages'
import { CaseNumber } from './CaseNumber'
import { MessageImage } from './MessageImage'

type State = 'Waiting' | 'Done' | 'Failed'

const CHECKS: { name: string; text: Partial<Record<State, string>> }[] = [
  {
    name: 'Steganography decoder',
    text: { Waiting: 'Reads the hidden bits from the image', Done: 'Hidden bits read from the image' },
  },
  {
    name: 'Extract encrypted payload',
    text: { Waiting: 'Separates nonce, ciphertext and tag', Done: 'Nonce, ciphertext and tag separated' },
  },
  {
    name: 'AES-GCM decryption',
    text: {
      Waiting: 'Checks the tag, then decrypts',
      Done: 'Tag verified, message decrypted',
      Failed: 'Authentication tag did not match',
    },
  },
]

type Props = {
  message: InboxMessage
  /** One state for each check. Without it, the checks are not shown. */
  states?: [State, State, State]
}

export function ReceivedImage({ message, states }: Props) {
  return (
    <section className="card received" aria-labelledby="received-title">
      <div>
        <h2 id="received-title">Received image</h2>
        <p className="soft">
          From <bdi>{message.sender_name}</bdi>
          {message.case_number && (
            <>
              , Case number <CaseNumber value={message.case_number} />
            </>
          )}
        </p>
      </div>
      <figure className="photo">
        <MessageImage path={message.image_url} alt="Received image" />
        <figcaption>Received image</figcaption>
      </figure>
      {states && (
        <ul className="checks">
          {CHECKS.map(({ name, text }, index) => {
            const state = states[index]
            return (
              <li key={name} className={state.toLowerCase()}>
                <span className="check-icon" aria-hidden="true">
                  {state === 'Done' && <Check size={14} strokeWidth={3} />}
                  {state === 'Failed' && <X size={14} strokeWidth={3} />}
                </span>
                <div>
                  <strong>{name}</strong>
                  <p>{text[state]}</p>
                </div>
                <span className="label">{state}</span>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
