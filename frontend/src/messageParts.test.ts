import { expect, test } from 'vitest'
import { messageParts } from './messageParts'

const numbers = (text: string) =>
  messageParts(text)
    .filter((part) => part.isNumber)
    .map((part) => part.text)

test('finds numbers and case numbers next to Arabic', () => {
  expect(numbers('رقم الملف 24-0203 في المحكمة.')).toEqual(['24-0203'])
  expect(numbers('الملف (24-CV-0203)، الساعة 10:00.')).toEqual(['24-CV-0203', '10:00'])
  expect(numbers('ملف٢٤-٠٢٠٣ بتاريخ 14/12/2026')).toEqual(['٢٤-٠٢٠٣', '14/12/2026'])
  expect(numbers('هاتف +971 50 123 4567 أو (050) 123-4567')).toEqual(['+971 50 123 4567', '(050) 123-4567'])
  expect(numbers('من 10 - 12 بنسبة 50% وحرارة -5')).toEqual(['10 - 12', '50%', '-5'])
  expect(numbers('البريد user1@example.com')).toEqual(['user1@example.com'])
  expect(numbers('لا أرقام هنا - no numbers')).toEqual([])
})

test('never changes the message', () => {
  const texts = ['', ' \n\n 24-0203\n', 'a 1,2 (3) -4- <b>5</b> 6 ', 'رقم 24-0203\r\n\t10-12،ق/7/٨', '1 '.repeat(3000), '-('.repeat(3000)]
  for (const text of texts) expect(messageParts(text).map((part) => part.text).join('')).toBe(text)
})
