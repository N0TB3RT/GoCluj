import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'

// Rubber banding: past the sheet's open end the pull keeps following the finger, ever more stiffly.
const rubber = (distance, size) => (0.55 * distance * size) / (size + 0.55 * distance)

// The bar holds only the logo and the page links: the list's own actions (search, filters,
// refresh) sit with the list.
function SiteHeader({ skipTo = '#continut' }) {
  const { pathname } = useLocation()
  const isHome = pathname === '/'
  const onMap = pathname === '/harta'
  // Off the home page the section links navigate home first; the home page scrolls to the hash.
  const NavLink = isHome ? 'a' : Link
  const target = (hash) => (isHome ? { href: hash } : { to: `/${hash}` })
  const [menuOpen, setMenuOpen] = useState(false)
  const menuButtonRef = useRef(null)
  const sheetRef = useRef(null)
  const drag = useRef(null)

  const closeMenu = useCallback((focusButton = false) => {
    setMenuOpen(false)
    if (focusButton) menuButtonRef.current?.focus()
  }, [])

  function toggleMenu() {
    if (!menuOpen) {
      // Origin awareness: the sheet opens out of the menu button, wherever it sits.
      const button = menuButtonRef.current?.getBoundingClientRect()
      const sheet = sheetRef.current?.getBoundingClientRect()
      if (button && sheet) {
        sheetRef.current.style.setProperty('--ox', `${button.left + button.width / 2 - sheet.left}px`)
        sheetRef.current.style.setProperty('--oy', `${button.top + button.height / 2 - sheet.top}px`)
      }
    }
    setMenuOpen(!menuOpen)
  }

  useEffect(() => {
    if (!menuOpen) return undefined
    function onKeyDown(event) {
      if (event.key === 'Escape') closeMenu(true)
    }
    const wide = window.matchMedia('(min-width: 768px)')
    const closeOnWide = () => { if (wide.matches) closeMenu() }
    const root = document.documentElement
    const previousOverflow = root.style.overflow
    root.style.overflow = 'hidden'
    wide.addEventListener('change', closeOnWide)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      root.style.overflow = previousOverflow
      wide.removeEventListener('change', closeOnWide)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [menuOpen, closeMenu])

  // Drag the sheet down to close it; pull it up past its end and it stretches, then springs back.
  function onSheetPointerDown(event) {
    if (event.pointerType === 'mouse' && event.button !== 0) return
    drag.current = { id: event.pointerId, y: event.clientY, t: event.timeStamp, dy: 0, active: false, lastY: event.clientY, lastT: event.timeStamp, v: 0 }
  }
  function onSheetPointerMove(event) {
    const d = drag.current
    if (!d || d.id !== event.pointerId) return
    const dy = event.clientY - d.y
    if (!d.active) {
      if (Math.abs(dy) < 8) return
      d.active = true
      sheetRef.current.setPointerCapture(event.pointerId)
      sheetRef.current.classList.add('is-dragging')
    }
    const dt = Math.max(1, event.timeStamp - d.lastT)
    d.v = (event.clientY - d.lastY) / dt
    d.lastY = event.clientY
    d.lastT = event.timeStamp
    d.dy = dy
    const size = sheetRef.current.offsetHeight || 600
    const offset = dy >= 0 ? dy : -rubber(-dy, size)
    sheetRef.current.style.setProperty('--drag', `${offset}px`)
  }
  function onSheetPointerUp(event) {
    const d = drag.current
    drag.current = null
    if (!d || !d.active || d.id !== event.pointerId) return
    const sheet = sheetRef.current
    sheet.classList.remove('is-dragging')
    // a click right after a drag must not follow a link
    const swallow = (clickEvent) => { clickEvent.preventDefault(); clickEvent.stopPropagation() }
    sheet.addEventListener('click', swallow, { capture: true, once: true })
    setTimeout(() => sheet.removeEventListener('click', swallow, { capture: true }), 0)
    if (d.dy > 110 || d.v > 0.6) {
      sheet.classList.add('is-flung')
      sheet.style.setProperty('--drag', '100%')
      setTimeout(() => {
        sheet.classList.remove('is-flung')
        sheet.style.setProperty('--drag', '0px')
        closeMenu(true)
      }, 220)
    } else {
      sheet.style.setProperty('--drag', '0px')   // springs back on --ease-spring
    }
  }

  return (
    <header className="nav">
      <div className="nav__bar wrap">
        <a className="skip-link" href={skipTo}>Sari la conținut</a>
        <NavLink className="nav__brand" {...target('#top')} aria-label="GoCluj, pagina principală" onClick={() => closeMenu()}>
          <img className="brand-image" src="/images/gocluj-white.svg" alt="GoCluj" width="150" height="40" />
        </NavLink>
        <div className="nav__end">
          <nav aria-label="Navigare principală" className="nav__words">
            <NavLink className="nav__word" {...target('#evenimente')}>Evenimente</NavLink>
            <Link className="nav__word" to="/harta" aria-current={onMap ? 'page' : undefined}>Hartă</Link>
            <NavLink className="nav__word" {...target('#surse')}>Surse</NavLink>
          </nav>
          <button
            ref={menuButtonRef}
            type="button"
            className="btn btn--secondary nav__toggle"
            aria-expanded={menuOpen}
            aria-controls="meniu"
            onClick={toggleMenu}
          >
            <span>{menuOpen ? 'Închide' : 'Meniu'}</span>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path className="nav__toggle-top" d={menuOpen ? 'm6 6 12 12' : 'M4 8h16'} stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
              <path className="nav__toggle-bottom" d={menuOpen ? 'M18 6 6 18' : 'M4 16h16'} stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
            </svg>
          </button>
        </div>
      </div>
      <div
        id="meniu"
        ref={sheetRef}
        className={`sheet ${menuOpen ? 'is-open' : ''}`}
        inert={!menuOpen}
        onPointerDown={onSheetPointerDown}
        onPointerMove={onSheetPointerMove}
        onPointerUp={onSheetPointerUp}
        onPointerCancel={onSheetPointerUp}
      >
        <span className="sheet__grabber" aria-hidden="true" />
        <nav aria-label="Meniu" className="sheet__links">
          <NavLink className="sheet__link" style={{ '--i': 0 }} {...target('#evenimente')} onClick={() => closeMenu()}>Evenimente</NavLink>
          <Link className="sheet__link" style={{ '--i': 1 }} to="/harta" aria-current={onMap ? 'page' : undefined} onClick={() => closeMenu()}>Hartă</Link>
          <NavLink className="sheet__link" style={{ '--i': 2 }} {...target('#surse')} onClick={() => closeMenu()}>Surse</NavLink>
        </nav>
        <p className="sheet__hint" style={{ '--i': 3 }}>Trage în jos ca să închizi meniul.</p>
      </div>
    </header>
  )
}

export default SiteHeader
