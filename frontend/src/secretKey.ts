/** The secret key that the receiver types, and what a failed try means. */

import { ApiError } from './api/client'
import { explainError } from './auth/formErrors'

export const KEY_NOT_VALID = 'The key is not valid. Check that you copied it completely.'

/** Remove spaces, new lines and the invisible signs that some chat apps add. */
export function cleanKey(text: string): string {
  return text.replace(/[\s\u200b-\u200f\u202a-\u202e\u2060-\u2069]/g, '')
}

/** The problem with a cleaned key, or null. The format is the same as in the backend. */
export function checkKey(key: string): string | null {
  if (!key) return 'Enter the secret key.'
  return /^[A-Za-z0-9_-]{43}=$/.test(key) ? null : KEY_NOT_VALID
}

export type OpenProblem =
  | { kind: 'authentication' } // a wrong key or a changed image: nobody can tell which
  | { kind: 'damaged' }
  | { kind: 'field'; text: string } // stay on the page and show the text under the key

export function explainOpenError(error: unknown): OpenProblem {
  if (error instanceof ApiError && typeof error.detail === 'string') {
    if (error.status === 422) return { kind: 'damaged' }
    // Both key errors are 400, so only the text tells them apart.
    if (error.status === 400 && error.detail.startsWith('Authentication failed'))
      return { kind: 'authentication' }
    if (error.status === 400) return { kind: 'field', text: KEY_NOT_VALID }
  }
  return {
    kind: 'field',
    text: explainError(error).form ?? 'Something went wrong. Please try again.',
  }
}
