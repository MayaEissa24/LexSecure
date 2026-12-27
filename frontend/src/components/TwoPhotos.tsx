import type { PreparedImage } from '../api/messages'
import { MessageImage } from './MessageImage'

/** The photo before and after the message was hidden. */
export function TwoPhotos({ image }: { image: PreparedImage }) {
  return (
    <div className="two-photos">
      <Photo path={image.original_url} name="Cover" text="Original cover" />
      <Photo path={image.image_url} name="Stego" text="Generated stego image" />
    </div>
  )
}

function Photo({ path, name, text }: { path: string; name: string; text: string }) {
  return (
    <div>
      <figure className="photo">
        <MessageImage path={path} alt={text} />
        <figcaption>{name}</figcaption>
      </figure>
      <p className="soft">{text}</p>
    </div>
  )
}
