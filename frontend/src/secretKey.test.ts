import { expect, test } from 'vitest'
import { ApiError, ServerUnreachableError } from './api/client'
import { checkKey, cleanKey, explainOpenError, KEY_NOT_VALID } from './secretKey'

const KEY = 'Ab3_-'.repeat(8) + 'xyz=' // 44 characters, not a real key

test('removes spaces, new lines and invisible signs', () => {
  expect(cleanKey(`  ${KEY.slice(0, 20)} \n\t${KEY.slice(20)}\u00a0`)).toBe(KEY)
  expect(cleanKey(`\u200e\u202a${KEY}\u202c\u200f\ufeff`)).toBe(KEY)
})

test('checks the 44-character format', () => {
  expect(checkKey(KEY)).toBeNull()
  expect(checkKey('')).toBe('Enter the secret key.')
  for (const wrong of [KEY.slice(1), KEY.slice(0, -1), KEY + 'A', KEY.replace('A', '+'), KEY.replace('A', 'س')])
    expect(checkKey(wrong)).toBe(KEY_NOT_VALID)
})

test('each backend error opens the right page', () => {
  expect(explainOpenError(new ApiError(400, 'Authentication failed: wrong key or corrupted message.')).kind).toBe('authentication')
  expect(explainOpenError(new ApiError(422, 'This image does not contain a valid LexSecure message.')).kind).toBe('damaged')
  expect(explainOpenError(new ApiError(400, KEY_NOT_VALID))).toEqual({ kind: 'field', text: KEY_NOT_VALID })
  // A 422 with a list is about a field, not about the image.
  expect(explainOpenError(new ApiError(422, [{ loc: ['body', 'key'], msg: 'x' }])).kind).toBe('field')
  expect(explainOpenError(new ServerUnreachableError())).toMatchObject({ text: expect.stringContaining("can't be reached") })
})
