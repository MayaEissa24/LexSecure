import { useLayoutEffect, useRef } from 'react'

export function reducedMotion(): boolean {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

/** Let the cards slide to their new places when a message opens or closes. */
export function useCardMovement(isOpen: boolean) {
  const list = useRef<HTMLUListElement>(null)
  const places = useRef(new Map<Element, { left: number; top: number }>())
  const wasOpen = useRef(isOpen)

  useLayoutEffect(() => {
    const before = places.current
    const now = new Map<Element, { left: number; top: number }>()
    const move = wasOpen.current !== isOpen && !reducedMotion()
    for (const card of list.current?.children ?? []) {
      if (!(card as HTMLElement).offsetParent) continue // hidden behind a message on a phone
      const { offsetLeft: left, offsetTop: top } = card as HTMLElement
      now.set(card, { left, top })
      const old = before.get(card)
      if (move && old && (old.left !== left || old.top !== top)) {
        card.animate(
          [{ transform: `translate(${old.left - left}px, ${old.top - top}px)` }, { transform: 'none' }],
          { duration: 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
        )
      }
    }
    places.current = now
    wasOpen.current = isOpen
  })

  return list
}
