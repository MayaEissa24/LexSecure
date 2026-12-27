import { Fragment } from 'react'
import { messageParts } from '../messageParts'

function isNumber(word: string): boolean {
  return messageParts(word).every((part) => part.isNumber)
}

/** A case number. Each word is separate, because next to Arabic letters a
 *  browser would show "24-0203" as "0203-24". */
export function CaseNumber({ value }: { value: string }) {
  return (
    <bdi>
      {value.split(' ').map((word, index) => (
        <Fragment key={index}>
          {index > 0 && ' '}
          <bdi className="word" dir={isNumber(word) ? 'ltr' : undefined}>
            {word}
          </bdi>
        </Fragment>
      ))}
    </bdi>
  )
}
