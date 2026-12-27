/** All requests to the backend go through this file.
 *
 * The login token lives only in this variable: never in browser storage, the
 * URL or the console. A page refresh deletes it.
 */

import { API_URL } from '../config'

let token: string | null = null
let onLoginExpired: () => void = () => {}

export function setToken(value: string | null): void {
  token = value
}

export function setLoginExpiredHandler(handler: () => void): void {
  onLoginExpired = handler
}

export type FieldProblem = { loc: (string | number)[]; msg: string }

/** The backend answered with an error. `detail` is a text, or a list of fields. */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly detail: string | FieldProblem[],
  ) {
    super(`The backend answered ${status}`)
  }
}

/** The backend did not answer: it is not running, or it took too long. */
export class ServerUnreachableError extends Error {}

type Options = {
  method?: 'GET' | 'POST'
  json?: unknown
  form?: Record<string, string>
  /** What a good answer contains. The default is JSON. */
  answer?: 'json' | 'blob'
  timeoutSeconds?: number
}

export async function request<T>(path: string, options: Options = {}): Promise<T> {
  const usedToken = token
  const headers: Record<string, string> = {}
  if (usedToken) headers.Authorization = `Bearer ${usedToken}`
  let body: BodyInit | undefined
  if (options.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.json)
  } else if (options.form) {
    body = new URLSearchParams(options.form)
  }

  let response: Response
  let data: unknown
  try {
    response = await fetch(API_URL + path, {
      method: options.method ?? 'GET',
      headers,
      body,
      cache: 'no-store',
      signal: AbortSignal.timeout((options.timeoutSeconds ?? 30) * 1000),
    })
    data = await (options.answer === 'blob' && response.ok ? response.blob() : response.json())
  } catch {
    throw new ServerUnreachableError()
  }
  if (response.ok) return data as T

  // Ignore a late answer that belongs to an earlier login.
  if (response.status === 401 && usedToken && usedToken === token) onLoginExpired()
  const detail = (data as { detail?: string | FieldProblem[] } | null)?.detail
  throw new ApiError(response.status, detail ?? '')
}
