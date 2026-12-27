/** Whole percentages that always make 100 together. */
export function percentages(stegoProbability: number): { cover: number; stego: number } {
  const stego = Math.round(stegoProbability * 100)
  return { cover: 100 - stego, stego }
}
