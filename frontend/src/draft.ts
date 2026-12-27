/** The message that the sender is writing, with its image and key.
 *
 * It lives only in this variable: never in browser storage, the URL or the
 * console. It stays while the sender looks at other pages, and is emptied when
 * the login ends. It is not React state, because React keeps old state in
 * memory for a while.
 */

import { useSyncExternalStore } from 'react'
import { forgetImages, prepareImage, type PreparedImage } from './api/messages'
import { checkMessage, checkReceiver, explainPrepareError, type MessageErrors } from './messageRules'

function emptyDraft() {
  return {
    email: '',
    caseNumber: '',
    message: '',
    reviewed: false,
    errors: {} as MessageErrors,
    busy: false,
    image: null as PreparedImage | null,
    /** Something changed after the image was made, so it must not be used. */
    imageIsOld: false,
    /** The image replaced another one, so an older key stopped working. */
    keyChanged: false,
  }
}

let draft = emptyDraft()
let version = 0
const listeners = new Set<() => void>()

function change(values: Partial<typeof draft>): void {
  Object.assign(draft, values)
  version++
  listeners.forEach((listener) => listener())
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** The current draft. The page is drawn again after each change. */
export function useDraft() {
  useSyncExternalStore(subscribe, () => version)
  return draft
}

export function editDraft(field: 'email' | 'caseNumber' | 'message', value: string): void {
  change({
    [field]: value,
    imageIsOld: true,
    reviewed: draft.reviewed && field !== 'message', // a changed message needs a new review
    errors: { ...draft.errors, [field]: undefined, form: undefined },
  })
}

export function reviewDraft(): boolean {
  const message = checkMessage(draft.message)
  change({ reviewed: !message, errors: { ...draft.errors, message, form: undefined } })
  return !message
}

/** Check everything, then make the image. Returns true when it is ready. */
export async function approveDraft(): Promise<boolean> {
  const errors = checkReceiver(draft.email, draft.caseNumber)
  if (!draft.reviewed) errors.form = 'Review your message first.'
  change({ errors })
  if (Object.keys(errors).length) return false
  if (draft.image && !draft.imageIsOld) return true // nothing changed: keep the image and the key
  return makeImage()
}

/** Make a new image with a new key. If it fails, the old image and key stay. */
export async function makeImage(): Promise<boolean> {
  const mine = draft
  if (mine.busy) return false
  const old = mine.image
  change({ busy: true, errors: {} })
  try {
    const image = await prepareImage(
      { receiver_email: mine.email.trim(), case_number: mine.caseNumber, message: mine.message },
      old?.message_id,
    )
    if (mine !== draft) return false // the user logged out while waiting
    if (old) forgetImages([old.image_url, old.original_url])
    change({ busy: false, image, imageIsOld: false, keyChanged: old !== null })
    return true
  } catch (error) {
    if (mine === draft) change({ busy: false, errors: explainPrepareError(error) })
    return false
  }
}

export function forgetDraft(): void {
  Object.assign(draft, emptyDraft()) // also empties it for code that still holds it
  draft = emptyDraft()
  change({})
}
