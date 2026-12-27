import { request } from './client'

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

export function forgetImages(): void {
  for (const image of images.values()) {
    image.then(
      (address) => URL.revokeObjectURL(address),
      () => {},
    )
  }
  images.clear()
}
