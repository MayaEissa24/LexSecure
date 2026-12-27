import { Fragment } from 'react'
import { messageParts } from '../messageParts'

/** The text of a message, for the receiver and for the sender's review box.
 *
 * Line breaks stay as typed, each line has the direction of its own language,
 * and numbers stay in the order they were typed. Only the display changes.
 */
export function MessageText({ text }: { text: string }) {
  return (
    <p className="message-text" dir="auto">
      {messageParts(text).map((part, index) =>
        part.isNumber ? (
          <bdi key={index} dir="ltr">
            {part.text}
          </bdi>
        ) : (
          <Fragment key={index}>{part.text}</Fragment>
        ),
      )}
    </p>
  )
}
