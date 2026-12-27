import { useEffect, useState } from 'react'
import { Link } from 'react-router'

/** The top bar of the start page. It becomes black when the page is scrolled. */
export function StartHeader() {
  const [scrolled, setScrolled] = useState(false)
  useEffect(() => {
    const update = () => setScrolled(window.scrollY > 10)
    update()
    window.addEventListener('scroll', update, { passive: true })
    return () => window.removeEventListener('scroll', update)
  }, [])
  return (
    <header className={scrolled ? 'start-header scrolled' : 'start-header'}>
      <div>
        <img className="logo" src="/logo.svg" alt="" />
        <span className="brand">LexSecure</span>
        <Link className="start-login" to="/login">
          Log in
        </Link>
        <Link className="button button-blue" to="/register">
          Register
        </Link>
      </div>
    </header>
  )
}
