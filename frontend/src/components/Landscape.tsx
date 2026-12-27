/** A flat drawing. The squares on the right stand for the hidden message. */

const SIZE = 18
const FIRST_COLUMN = 23
const COLUMNS = 17
const ROWS = 50

/** Always the same "random" number from 0 to 1 for the same place. */
function noise(column: number, row: number): number {
  const value = Math.sin(column * 127.1 + row * 311.7) * 43758.5453
  return value - Math.floor(value)
}

// More squares appear closer to the right edge.
const squares = Array.from({ length: COLUMNS * ROWS }, (_, index) => {
  const column = index % COLUMNS
  const row = Math.floor(index / COLUMNS)
  return { column, row, shown: noise(column, row) < ((column + 1) / COLUMNS) ** 2 * 0.75 }
}).filter((square) => square.shown)

export function Landscape() {
  return (
    <svg viewBox="0 0 720 900" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="720" height="900" fill="var(--art-sky-top)" />
      <rect y="210" width="720" height="690" fill="var(--art-sky-middle)" />
      <rect y="370" width="720" height="530" fill="var(--art-sky-low)" />
      <circle cx="235" cy="385" r="62" fill="var(--art-sun)" />
      <path
        d="M0 520 L110 425 L190 490 L330 370 L440 480 L560 385 L720 500 V900 H0Z"
        fill="var(--art-mountain-far)"
      />
      <path
        d="M0 610 L90 540 L210 620 L400 455 L520 570 L610 505 L720 590 V900 H0Z"
        fill="var(--art-mountain-middle)"
      />
      <path
        d="M0 660 L150 580 L300 680 L470 590 L600 680 L720 620 V900 H0Z"
        fill="var(--art-mountain-near)"
      />
      <path d="M0 770 Q200 710 400 765 T720 745 V900 H0Z" fill="var(--art-ground)" />
      {squares.map(({ column, row }) => (
        <rect
          key={`${column}-${row}`}
          x={(FIRST_COLUMN + column) * SIZE}
          y={row * SIZE}
          width={SIZE}
          height={SIZE}
          shapeRendering="crispEdges"
          fill={noise(row, column) < 0.4 ? 'var(--art-pixel-red)' : 'var(--art-pixel-light)'}
        />
      ))}
    </svg>
  )
}
