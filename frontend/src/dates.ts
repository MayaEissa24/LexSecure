/** Short dates for the inbox, in the time zone of the computer. */

const LANGUAGE = 'en-GB'

function startOfDay(date: Date): number {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
}

/** Whole days between two dates. Rounding is for days with 23 or 25 hours. */
function daysAgo(date: Date, now: Date): number {
  return Math.round((startOfDay(now) - startOfDay(date)) / 86_400_000)
}

function time(date: Date): string {
  return date.toLocaleTimeString(LANGUAGE, { hour: '2-digit', minute: '2-digit' })
}

function day(date: Date, now: Date): string {
  const year = date.getFullYear() === now.getFullYear() ? undefined : 'numeric'
  return date.toLocaleDateString(LANGUAGE, { day: 'numeric', month: 'short', year })
}

/** For the list: "14:20", "Yesterday", "Mon" or "3 Nov". */
export function shortDate(iso: string, now = new Date()): string {
  const date = new Date(iso)
  const days = daysAgo(date, now)
  if (days <= 0) return time(date)
  if (days === 1) return 'Yesterday'
  if (days < 7) return date.toLocaleDateString(LANGUAGE, { weekday: 'short' })
  return day(date, now)
}

/** For one message: "14:20", "yesterday at 14:20" or "3 Nov at 14:20". */
export function longDate(iso: string, now = new Date()): string {
  const date = new Date(iso)
  const days = daysAgo(date, now)
  if (days <= 0) return time(date)
  return `${days === 1 ? 'yesterday' : day(date, now)} at ${time(date)}`
}

/** "Good morning", "Good afternoon" or "Good evening". */
export function greeting(now = new Date()): string {
  const hour = now.getHours()
  if (hour >= 5 && hour < 12) return 'Good morning'
  if (hour >= 12 && hour < 18) return 'Good afternoon'
  return 'Good evening'
}
