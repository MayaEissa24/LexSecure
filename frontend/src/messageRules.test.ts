import { expect, test } from 'vitest'
import { ApiError, ServerUnreachableError } from './api/client'
import { checkMessage, checkReceiver, explainPrepareError, payloadSize } from './messageRules'

test('counts bytes like the backend: at most 6,587', () => {
  expect(checkMessage(' \n ')).toBe('Write a message first.')
  expect(checkMessage('a'.repeat(6587))).toBeUndefined()
  expect(checkMessage('a'.repeat(6588))).toContain('too long')
  expect(checkMessage('س'.repeat(3293))).toBeUndefined()
  expect(checkMessage('س'.repeat(3294))).toContain('too long')
})

test('checks the email and the case number like the backend', () => {
  for (const good of ['', '  ', '24-0817', 'CASE 2026/12-000.417', 'قضية ٢٤-٠٢٠٣', ' a   b '])
    expect(checkReceiver('a@example.com', good)).toEqual({})
  for (const bad of ['a'.repeat(21), '24_0817', '24#1', 'a,b'])
    expect(checkReceiver('a@example.com', bad).caseNumber).toBeDefined()
  expect(checkReceiver(' ', '').email).toBe("Enter the receiver's email.")
  expect(checkReceiver('no-email', '').email).toContain('valid email')
})

test('shows the real size', () => {
  expect(payloadSize('a'.repeat(100))).toEqual({ bytes: 137, percent: 2 })
  expect(payloadSize('a')).toEqual({ bytes: 38, percent: 1 })
  expect(payloadSize('a'.repeat(6587))).toEqual({ bytes: 6624, percent: 100 })
})

test('each backend error goes to its field', () => {
  expect(explainPrepareError(new ApiError(404, 'No user has this email.'))).toEqual({ email: 'No user has this email.' })
  expect(explainPrepareError(new ApiError(422, 'The message is empty.'))).toEqual({ message: 'The message is empty.' })
  expect(Object.keys(explainPrepareError(new ApiError(422, [{ loc: ['body', 'case_number'], msg: '' }])))).toEqual(['caseNumber'])
  expect(explainPrepareError(new ApiError(503, 'No cover photos.'))).toEqual({ form: 'No cover photos.' })
  expect(explainPrepareError(new ServerUnreachableError()).form).toContain("can't be reached")
})
