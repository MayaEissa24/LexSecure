type Props = {
  names: string[]
  /** Number of the current step, starting at 1. Use names.length + 1 when all are done. */
  current: number
}

export function Steps({ names, current }: Props) {
  return (
    <ol className="steps">
      {names.map((name, index) => {
        const number = index + 1
        const state = number < current ? 'done' : number === current ? 'current' : undefined
        return (
          <li key={name} className={state} aria-current={state === 'current' ? 'step' : undefined}>
            <span>{number}</span>
            {name}
          </li>
        )
      })}
    </ol>
  )
}
