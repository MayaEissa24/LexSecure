/** Checks for a new message, and backend errors in simple words. */

import { ApiError } from './api/client'
import { explainError, isEmail, TEXT } from './auth/formErrors'
import { MESSAGE_LIMIT, PAYLOAD_LIMIT, PAYLOAD_OVERHEAD } from './config'

export type MessageErrors = { email?: string; caseNumber?: string; message?: string; form?: string }

const CASE_NUMBER = 'Use at most 20 characters: letters, numbers, spaces and - / . only.'
const TOO_LONG = 'The message is too long for one image. Please make it shorter.'

/** Bytes, not letters, like the backend: an Arabic letter needs 2 bytes. */
export function countBytes(text: string): number {
  return new TextEncoder().encode(text).length
}

export function checkMessage(message: string): string | undefined {
  if (!message.trim()) return 'Write a message first.'
  return countBytes(message) > MESSAGE_LIMIT ? TOO_LONG : undefined
}

export function checkReceiver(email: string, caseNumber: string): MessageErrors {
  const errors: MessageErrors = {}
  if (!email.trim()) errors.email = "Enter the receiver's email."
  else if (!isEmail(email)) errors.email = TEXT.email
  const cleaned = caseNumber.trim().replace(/\s+/g, ' ')
  if ([...cleaned].length > 20 || !/^[\p{L}\p{N} /.-]*$/u.test(cleaned)) errors.caseNumber = CASE_NUMBER
  return errors
}

/** The size of the encrypted message, and how much of the image it uses. */
export function payloadSize(message: string): { bytes: number; percent: number } {
  const bytes = countBytes(message) + PAYLOAD_OVERHEAD
  return { bytes, percent: Math.max(1, Math.round((bytes / PAYLOAD_LIMIT) * 100)) }
}

/** Put each backend error next to its field. */
export function explainPrepareError(error: unknown): MessageErrors {
  if (error instanceof ApiError) {
    const { status, detail } = error
    if (status === 404) return { email: 'No user has this email.' }
    if (typeof detail === 'string' && status === 422) return { message: detail }
    if (typeof detail === 'string' && (status === 409 || status === 503) && detail) return { form: detail }
    if (Array.isArray(detail)) {
      const errors: MessageErrors = {}
      for (const { loc } of detail) {
        if (loc.includes('receiver_email')) errors.email = TEXT.email
        if (loc.includes('case_number')) errors.caseNumber = CASE_NUMBER
        if (loc.includes('message')) errors.message = TOO_LONG
      }
      if (Object.keys(errors).length) return errors
    }
  }
  return { form: explainError(error).form ?? 'Something went wrong. Please try again.' }
}
