import type { ReactNode } from 'react'

/** One small grey box in a <dl className="facts">. */
export function Fact({ name, value }: { name: string; value: ReactNode }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>{value}</dd>
    </div>
  )
}
