/** Checks for the login and register forms, and backend errors in simple words. */

import { ApiError } from '../api/client'

export type FormErrors = { form?: string; email?: string; fullName?: string; password?: string }

export const TEXT = {
  email: 'Enter a valid email address, for example name@example.com.',
  fullName: 'Enter your full name, at most 100 characters.',
  shortPassword: 'Use at least 8 characters.',
  longPassword: 'This password is too long. Please use a shorter one.',
  password: 'This password is not accepted. Please choose another one.',
}

const MAX_PASSWORD_BYTES = 72 // the same limit as the backend

export function isEmail(text: string): boolean {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(text.trim())
}

export function checkLogin(email: string, password: string): FormErrors {
  const errors: FormErrors = {}
  if (!email.trim()) errors.email = 'Enter your email.'
  if (!password) errors.password = 'Enter your password.'
  return errors
}

export function checkRegister(fullName: string, email: string, password: string): FormErrors {
  const errors: FormErrors = {}
  const nameLength = [...fullName.trim()].length
  if (nameLength < 1 || nameLength > 100) errors.fullName = TEXT.fullName
  if (!isEmail(email)) errors.email = TEXT.email
  if ([...password].length < 8) errors.password = TEXT.shortPassword
  else if (new TextEncoder().encode(password).length > MAX_PASSWORD_BYTES)
    errors.password = TEXT.longPassword
  return errors
}

/** Turn a failed request into messages for the form. */
export function explainError(error: unknown): FormErrors {
  if (!(error instanceof ApiError)) {
    return { form: "The server can't be reached. Please try again." }
  }
  if (error.status === 401) return { form: 'The email or password is wrong.' }
  if (error.status === 409) return { email: 'This email is already used. Please log in instead.' }

  const errors: FormErrors = {}
  if (Array.isArray(error.detail)) {
    for (const { loc } of error.detail) {
      if (loc.includes('email')) errors.email = TEXT.email
      if (loc.includes('full_name')) errors.fullName = TEXT.fullName
      if (loc.includes('password')) errors.password = TEXT.password
    }
  }
  return Object.keys(errors).length ? errors : { form: 'Something went wrong. Please try again.' }
}
