/** A short film in SVG: a message turns into small squares, and the squares
 *  disappear into an ordinary photo. The movement is in styles.css. */

import type { CSSProperties } from 'react'

const MESSAGE = ['Meet me at 10.', 'Bring the contract.']

const SIZE = 18
const STEP = 24
const COLUMNS = 12
const ROWS = 5
const COLORS = ['var(--scene-pixel-white)', 'var(--scene-pixel-purple)', 'var(--scene-pixel-blue)']

// The squares start on the message and end somewhere on the photo.
const START = { x: 92, y: 236 }
const PHOTO = { x: 566, y: 96, width: 324, height: 348 }
const PHOTO_COLUMNS = Math.floor(PHOTO.width / STEP)
const PHOTO_ROWS = Math.floor(PHOTO.height / STEP)

/** Mix the numbers from 0 to count - 1. The order looks random, but is always the same. */
function mixedNumbers(count: number): number[] {
  const numbers = Array.from({ length: count }, (_, index) => index)
  let state = 2026
  for (let last = count - 1; last > 0; last--) {
    state = (state * 48271) % 2147483647
    const other = state % (last + 1)
    ;[numbers[last], numbers[other]] = [numbers[other], numbers[last]]
  }
  return numbers
}

const places = mixedNumbers(PHOTO_COLUMNS * PHOTO_ROWS)
const order = mixedNumbers(COLUMNS * ROWS)

const squares = Array.from({ length: COLUMNS * ROWS }, (_, index) => {
  const x = START.x + (index % COLUMNS) * STEP
  const y = START.y + Math.floor(index / COLUMNS) * STEP
  const place = places[index]
  const endX = PHOTO.x + 3 + (place % PHOTO_COLUMNS) * STEP
  const endY = PHOTO.y + 3 + Math.floor(place / PHOTO_COLUMNS) * STEP
  const style = {
    '--x': `${endX - x}px`,
    '--y': `${endY - y}px`,
    '--delay': `${order[index] / 75}s`,
  } as CSSProperties
  return { x, y, style, color: COLORS[order[index] % COLORS.length] }
})

export function HiddenMessageScene() {
  return (
    <svg className="scene" viewBox="0 0 960 540" aria-hidden="true">
      <rect width="960" height="540" fill="var(--scene-back)" />

      <rect x="64" y="136" width="360" height="268" rx="20" fill="var(--scene-card)" />
      <circle cx="108" cy="184" r="18" fill="var(--scene-pixel-purple)" />
      <rect x="140" y="170" width="120" height="10" rx="5" fill="var(--scene-soft)" />
      <rect x="140" y="188" width="74" height="10" rx="5" fill="var(--scene-soft)" opacity="0.5" />
      <g className="scene-message">
        {MESSAGE.map((line, index) => (
          <g key={line}>
            <text x="90" y={272 + index * 46} fontSize="32" fontWeight="500" fill="var(--scene-text)">
              {line}
            </text>
            {/* This box covers the line and gets smaller, so the line looks typed. */}
            <rect
              className={`scene-cover scene-cover-${index + 1}`}
              x="86"
              y={240 + index * 46}
              width="326"
              height="44"
              fill="var(--scene-card)"
            />
          </g>
        ))}
      </g>

      <clipPath id="scene-photo">
        <rect {...PHOTO} rx="10" />
      </clipPath>
      <rect
        className="scene-glow"
        x={PHOTO.x - 14}
        y={PHOTO.y - 14}
        width={PHOTO.width + 28}
        height={PHOTO.height + 28}
        rx="20"
        fill="var(--scene-frame)"
      />
      <g clipPath="url(#scene-photo)">
        <rect {...PHOTO} fill="var(--scene-sky-top)" />
        <rect x="566" y="190" width="324" height="254" fill="var(--scene-sky-middle)" />
        <rect x="566" y="250" width="324" height="194" fill="var(--scene-sky-low)" />
        <circle cx="666" cy="256" r="34" fill="var(--scene-sun)" />
        <path d="M566 320 L626 262 L676 300 L756 218 L826 286 L890 244 V444 H566Z" fill="var(--scene-hill-far)" />
        <path d="M566 356 L640 312 L700 350 L800 284 L890 344 V444 H566Z" fill="var(--scene-hill-middle)" />
        <path d="M566 398 Q660 352 750 390 T890 372 V444 H566Z" fill="var(--scene-hill-near)" />
      </g>

      {squares.map(({ x, y, style, color }) => (
        <rect
          key={`${x}-${y}`}
          className="scene-square"
          x={x}
          y={y}
          width={SIZE}
          height={SIZE}
          fill={color}
          style={style}
        />
      ))}
    </svg>
  )
}
