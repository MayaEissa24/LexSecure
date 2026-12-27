/** The message that the sender is writing, with its image and key.
 *
 * It lives only in this variable: never in browser storage, the URL or the
 * console. It stays while the sender looks at other pages, and is emptied when
 * the login ends. It is not React state, because React keeps old state in
 * memory for a while.
 */

import { useSyncExternalStore } from 'react'
import { checkImage, explainImage, type DetectorResult, type ShapResult } from './api/detection'
import { forgetImages, prepareImage, sendImage, type PreparedImage } from './api/messages'
import { explainError } from './auth/formErrors'
import { checkMessage, checkReceiver, explainPrepareError, type MessageErrors } from './messageRules'

/** What the "Message sent" page shows. It contains no message and no key. */
export type SentMessage = {
  imageUrl: string
  receiver: string
  caseNumber: string | null
  sentAt: string | null
}

type Check<Result> = Result | 'loading' | 'failed' | null

/** Everything that belongs to one image. It starts again with every new image. */
function emptyChecks() {
  return {
    detector: null as Check<DetectorResult>,
    shap: null as Check<ShapResult>,
    keyCopied: false,
    /** The sender clicked Send without ticking the box. */
    boxMissing: false,
  }
}

function emptyDraft() {
  return {
    email: '',
    caseNumber: '',
    message: '',
    reviewed: false,
    errors: {} as MessageErrors,
    busy: null as 'image' | 'sending' | null,
    image: null as PreparedImage | null,
    /** Something changed after the image was made, so it must not be used. */
    imageIsOld: false,
    /** The image replaced another one, so an older key stopped working. */
    keyChanged: false,
    ...emptyChecks(),
    sent: null as SentMessage | null,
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
  change({ busy: 'image', errors: {} })
  try {
    const image = await prepareImage(
      { receiver_email: mine.email.trim(), case_number: mine.caseNumber, message: mine.message },
      old?.message_id,
    )
    if (mine !== draft) return false // the user logged out while waiting
    if (old) forgetImages([old.image_url, old.original_url])
    change({ ...emptyChecks(), busy: null, image, imageIsOld: false, keyChanged: old !== null, sent: null })
    return true
  } catch (error) {
    if (mine === draft) change({ busy: null, errors: explainPrepareError(error) })
    return false
  }
}

/** Ask the detector and SHAP about the image. If one fails, the other still works,
 *  and the message can still be sent. */
export function checkDraft(): void {
  const mine = draft
  const { image } = mine
  if (!image) return
  const isCurrent = () => mine === draft && mine.image === image
  if (mine.detector === null || mine.detector === 'failed') {
    change({ detector: 'loading' })
    checkImage(image.message_id).then(
      (detector) => isCurrent() && change({ detector }),
      () => isCurrent() && change({ detector: 'failed' }),
    )
  }
  if (mine.shap === null || mine.shap === 'failed') {
    change({ shap: 'loading' })
    explainImage(image.message_id).then(
      (shap) => isCurrent() && change({ shap }),
      () => isCurrent() && change({ shap: 'failed' }),
    )
  }
}

export function tickKeyCopied(keyCopied: boolean): void {
  change({ keyCopied, boxMissing: false })
}

/** Send the image. Afterwards, the message and the key are gone from the page. */
export async function sendDraft(): Promise<void> {
  const mine = draft
  const { image } = mine
  if (!image || mine.imageIsOld || mine.busy) return // also stops a second click
  if (!mine.keyCopied) return change({ boxMissing: true })
  change({ busy: 'sending', errors: {} })
  try {
    const sentAt = await sendImage(image.message_id)
    if (mine !== draft) return // the user logged out while waiting
    forgetImages([image.original_url])
    const sent = {
      imageUrl: image.image_url,
      receiver: image.receiver_email,
      caseNumber: image.case_number,
      sentAt,
    }
    emptyMemory()
    change({ sent })
  } catch (error) {
    if (mine === draft)
      change({
        busy: null,
        errors: { form: explainError(error).form ?? 'Something went wrong. Please try again.' },
      })
  }
}

function emptyMemory(): void {
  Object.assign(draft, emptyDraft()) // also empties it for code that still holds it
  draft = emptyDraft()
}

export function forgetDraft(): void {
  emptyMemory()
  change({})
}
