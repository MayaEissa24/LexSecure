import type { ReactNode } from 'react'

type Props = { kind: 'info' | 'success' | 'warning' | 'error'; children: ReactNode }

export function Notice({ kind, children }: Props) {
  return (
    <p className={`notice notice-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      {children}
    </p>
  )
}
