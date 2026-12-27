import { expect, test } from 'vitest'
import { percentages } from './percentages'

test('the two percentages always make 100', () => {
  expect(percentages(0.505)).toEqual({ cover: 49, stego: 51 })
  expect(percentages(0.4949)).toEqual({ cover: 51, stego: 49 })
  expect(percentages(0)).toEqual({ cover: 100, stego: 0 })
  for (let p = 0; p <= 1; p += 0.001) expect(percentages(p).cover + percentages(p).stego).toBe(100)
})
