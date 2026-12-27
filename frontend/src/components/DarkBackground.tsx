/** The slowly moving purple light behind the start, login and register pages. */
export function DarkBackground() {
  return (
    <div className="dark-art" aria-hidden="true">
      <div className="light light-left" />
      <div className="light light-right" />
      <div className="light light-shade" />
    </div>
  )
}
