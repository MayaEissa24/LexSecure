type Props = { name: string; percent: number; color: 'stego' | 'cover'; hint?: string }

/** One line of a small bar chart. */
export function Bar({ name, percent, color, hint }: Props) {
  return (
    <li className="bar">
      <span>
        {name}
        {hint && <span className="only-read"> {hint}</span>}
      </span>
      <span className="bar-line" aria-hidden="true">
        <span className={`bar-${color}`} style={{ width: `${percent}%` }} />
      </span>
      <strong>{percent}%</strong>
    </li>
  )
}
