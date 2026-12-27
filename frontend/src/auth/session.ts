/** When does the login end? */

import { LOGIN_WARNING_MINUTES } from '../config'

/** Read the end time (in milliseconds) from the login token. */
export function tokenEndsAt(token: string): number {
  const claims = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')
  return JSON.parse(atob(claims)).exp * 1000
}

/** The warning to show now, or null when there is still enough time. */
export function loginWarning(endsAt: number, now: number): string | null {
  const minutes = Math.ceil((endsAt - now) / 60_000)
  if (minutes > LOGIN_WARNING_MINUTES || minutes <= 0) return null
  return `Your login ends in ${minutes} ${minutes === 1 ? 'minute' : 'minutes'}. Finish or copy your text.`
}
