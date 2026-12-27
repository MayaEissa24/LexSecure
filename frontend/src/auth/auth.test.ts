import { describe, expect, test } from 'vitest'
import { ApiError, ServerUnreachableError } from '../api/client'
import { checkLogin, checkRegister, explainError } from './formErrors'
import { loginWarning, tokenEndsAt } from './session'

describe('register form', () => {
  test('accepts good input', () => {
    expect(checkRegister('Hana', 'a@example.com', '12345678')).toEqual({})
    expect(checkRegister('هناء', ' a@example.com ', 'كلمةسرية')).toEqual({})
  })

  test('puts each problem next to its field', () => {
    expect(Object.keys(checkRegister('  ', 'no-email', '1234567')).sort()).toEqual([
      'email',
      'fullName',
      'password',
    ])
    expect(checkRegister('x'.repeat(101), 'a@example.com', '12345678').fullName).toBeDefined()
  })

  test('counts password bytes like the backend', () => {
    expect(checkRegister('A', 'a@example.com', 'س'.repeat(36))).toEqual({})
    expect(checkRegister('A', 'a@example.com', 'س'.repeat(37)).password).toContain('too long')
  })
})

test('login form needs both fields', () => {
  expect(checkLogin(' ', '')).toEqual({ email: 'Enter your email.', password: 'Enter your password.' })
})

test('backend errors become simple words in the right place', () => {
  expect(explainError(new ServerUnreachableError()).form).toContain("can't be reached")
  expect(explainError(new ApiError(401, '')).form).toBe('The email or password is wrong.')
  expect(explainError(new ApiError(409, '')).email).toContain('already used')
  expect(explainError(new ApiError(500, '')).form).toContain('Something went wrong')
  const password = explainError(new ApiError(422, [{ loc: ['body', 'password'], msg: 'x' }]))
  expect(Object.keys(password)).toEqual(['password'])
})

test('reads the end of the login from the token', () => {
  const claims = btoa(JSON.stringify({ sub: '1', exp: 1_800_000_000 })).replace(/=/g, '')
  expect(tokenEndsAt(`x.${claims}.y`)).toBe(1_800_000_000_000)
})

test('warns only in the last 5 minutes', () => {
  const minute = 60_000
  expect(loginWarning(10 * minute, 4 * minute)).toBeNull()
  expect(loginWarning(10 * minute, 5 * minute)).toBe(
    'Your login ends in 5 minutes. Finish or copy your text.',
  )
  expect(loginWarning(10 * minute, 9.5 * minute)).toContain('1 minute.')
  expect(loginWarning(10 * minute, 10 * minute)).toBeNull()
})
