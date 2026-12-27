/** A small drawing of an open envelope with a photo in it. */
export function EmptyInbox() {
  return (
    <svg className="empty-drawing" viewBox="0 0 220 160" aria-hidden="true">
      <ellipse cx="110" cy="146" rx="78" ry="8" fill="var(--color-selected)" />
      <path d="M40 72 L110 22 L180 72 V138 H40Z" fill="var(--scene-hill-middle)" />
      <rect x="66" y="26" width="88" height="86" rx="8" fill="var(--color-card)" stroke="var(--scene-sky-low)" strokeWidth="2" />
      <rect x="73" y="33" width="74" height="60" rx="4" fill="var(--scene-sky-low)" />
      <circle cx="92" cy="50" r="8" fill="var(--scene-sun)" />
      <path d="M73 82 L94 62 L108 74 L126 54 L147 78 V93 H73Z" fill="var(--scene-hill-far)" />
      <path d="M40 74 L110 116 L180 74 V134 Q180 140 174 140 H46 Q40 140 40 134Z" fill="var(--color-primary)" />
      <path d="M42 138 L98 109 L110 116 L122 109 L178 138" fill="none" stroke="var(--color-primary-glow)" strokeWidth="3" strokeLinejoin="round" />
      <rect x="164" y="34" width="9" height="9" fill="var(--scene-pixel-purple)" />
      <rect x="177" y="46" width="9" height="9" fill="var(--scene-pixel-blue)" />
      <rect x="180" y="24" width="7" height="7" fill="var(--scene-sky-low)" />
      <rect x="44" y="40" width="7" height="7" fill="var(--scene-pixel-purple)" />
      <rect x="33" y="52" width="9" height="9" fill="var(--scene-sky-low)" />
    </svg>
  )
}
