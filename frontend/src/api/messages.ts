import { ApiError, request } from './client'

export type InboxMessage = {
  id: number
  sender_name: string
  sender_email: string
  case_number: string | null
  sent_at: string
  opened_at: string | null
  status: 'New' | 'Opened'
  image_url: string
}

/** The messages sent to the logged-in user, newest first. */
export function getInbox(): Promise<InboxMessage[]> {
  return request('/api/messages/inbox')
}

export type PreparedImage = {
  message_id: number
  receiver_email: string
  case_number: string | null
  image_url: string
  original_url: string
  /** The backend gives the key only once. Never save or log it. */
  key: string
}

export type NewMessage = { receiver_email: string; case_number: string; message: string }

/** Encrypt and hide a message. Nothing is sent to the receiver yet.
 *  With `replaceId`, the old image is deleted and its key stops working. */
export async function prepareImage(message: NewMessage, replaceId?: number): Promise<PreparedImage> {
  const prepare = (replace_message_id?: number) =>
    request<PreparedImage>('/api/steganography/prepare', {
      method: 'POST',
      json: { ...message, replace_message_id },
      timeoutSeconds: 60, // the backend tries up to 5 photos
    })
  try {
    return await prepare(replaceId)
  } catch (error) {
    // The old image is already gone, for example because an answer got lost.
    const gone = error instanceof ApiError && error.status === 404 && error.detail === 'Message not found.'
    if (replaceId === undefined || !gone) throw error
    return prepare()
  }
}

/** Deliver the image to the receiver. Returns the time, or null if an earlier try
 *  already delivered it and only its answer got lost. */
export async function sendImage(id: number): Promise<string | null> {
  try {
    return (await request<{ sent_at: string }>(`/api/messages/${id}/send`, { method: 'POST' })).sent_at
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) return null
    throw error
  }
}

/** Read the hidden message with the secret key. Nothing is saved: the caller has the only copy. */
export async function openMessage(id: number, key: string): Promise<string> {
  const answer = await request<{ message: string }>('/api/steganography/extract', {
    method: 'POST',
    json: { message_id: id, key },
  })
  return answer.message
}

// An <img> can't send the login token, so each image is downloaded here once.
// The images stay only in the page's memory, until the user logs out.
const images = new Map<string, Promise<string>>()

/** Download an image and return an address that works in <img src>. */
export function getImage(path: string): Promise<string> {
  const known = images.get(path)
  if (known) return known
  const image = request<Blob>(path, { answer: 'blob' }).then((blob) => URL.createObjectURL(blob))
  images.set(path, image)
  image.catch(() => {
    if (images.get(path) === image) images.delete(path) // try again next time
  })
  return image
}

export function forgetImages(paths: Iterable<string> = [...images.keys()]): void {
  for (const path of paths) {
    images.get(path)?.then(
      (address) => URL.revokeObjectURL(address),
      () => {},
    )
    images.delete(path)
  }
}
