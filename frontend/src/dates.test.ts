import { expect, test } from 'vitest'
import { greeting, longDate, shortDate } from './dates'

// Sunday 27 December 2026, 15:00 on this computer.
const now = new Date(2026, 11, 27, 15, 0)
const at = (...parts: [number, number, number, number, number]) => new Date(...parts).toISOString()

test('the list shows the time, the day or the date', () => {
  expect(shortDate(at(2026, 11, 27, 14, 20), now)).toBe('14:20')
  expect(shortDate(at(2026, 11, 27, 0, 5), now)).toBe('00:05')
  expect(shortDate(at(2026, 11, 26, 23, 59), now)).toBe('Yesterday')
  expect(shortDate(at(2026, 11, 21, 9, 0), now)).toBe('Mon')
  expect(shortDate(at(2026, 11, 20, 9, 0), now)).toBe('20 Dec')
  expect(shortDate(at(2025, 10, 3, 9, 0), now)).toBe('3 Nov 2025')
})

test('one message also shows the time', () => {
  expect(longDate(at(2026, 11, 27, 14, 20), now)).toBe('14:20')
  expect(longDate(at(2026, 11, 26, 9, 5), now)).toBe('yesterday at 09:05')
  expect(longDate(at(2026, 10, 3, 9, 5), now)).toBe('3 Nov at 09:05')
})

test('a server clock that is a little ahead still shows the time', () => {
  expect(shortDate(at(2026, 11, 28, 0, 1), new Date(2026, 11, 27, 23, 59))).toBe('00:01')
})

test('the greeting follows the time of day', () => {
  const at = (hour: number) => greeting(new Date(2026, 11, 27, hour, 0))
  expect([5, 11].map(at)).toEqual(['Good morning', 'Good morning'])
  expect([12, 17].map(at)).toEqual(['Good afternoon', 'Good afternoon'])
  expect([18, 23, 0, 4].map(at)).toEqual(Array(4).fill('Good evening'))
})
