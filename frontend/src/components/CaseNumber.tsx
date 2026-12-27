import { Fragment } from 'react'

/** A case number. Each word is separate, because next to Arabic letters a
 *  browser would show "24-0203" as "0203-24". */
export function CaseNumber({ value }: { value: string }) {
  return (
    <bdi>
      {value.split(' ').map((word, index) => (
        <Fragment key={index}>
          {index > 0 && ' '}
          <bdi className="word">{word}</bdi>
        </Fragment>
      ))}
    </bdi>
  )
}
