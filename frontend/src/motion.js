import { flushSync } from 'react-dom'

const reducedQuery = typeof matchMedia === 'function' ? matchMedia('(prefers-reduced-motion: reduce)') : null
export const prefersReducedMotion = () => !!reducedQuery?.matches

// Origin awareness: a pressed control remembers where the pointer touched it, so its press wash
// grows out of that point (CSS reads --px / --py) instead of the centre.
export function installPressOrigin() {
  if (typeof document === 'undefined') return () => {}
  function onPointerDown(event) {
    const target = event.target instanceof Element ? event.target.closest('.btn, .press') : null
    if (!target) return
    const rect = target.getBoundingClientRect()
    target.style.setProperty('--px', `${event.clientX - rect.left}px`)
    target.style.setProperty('--py', `${event.clientY - rect.top}px`)
    // restart the wash on every press, even a quick second one
    target.classList.remove('is-pressed')
    void target.offsetWidth
    target.classList.add('is-pressed')
  }
  function onAnimationEnd(event) {
    if (event.animationName === 'press-wash' && event.target instanceof Element) event.target.classList.remove('is-pressed')
  }
  document.addEventListener('pointerdown', onPointerDown, { passive: true })
  document.addEventListener('animationend', onAnimationEnd)
  return () => {
    document.removeEventListener('pointerdown', onPointerDown)
    document.removeEventListener('animationend', onAnimationEnd)
  }
}

// Scroll-linked red glows (transform only, so the scroll stays smooth).
// 1. The page glow: two big red lights fixed behind every page (.page-glow, made here, outside React),
//    which sway across the screen as the page scrolls, so the red shows between the cards and moves.
// 2. [data-glow] elements with an opaque ground of their own (the footer) get --gp, and CSS moves their
//    glows by it. "end": 0 once the page bottom is reached, larger the further away it still is;
//    "top": 0 until the element's top reaches the top of the screen, then grows.
export function installScrollGlow() {
  if (typeof window === 'undefined') return () => {}
  const layer = document.createElement('div')
  layer.className = 'page-glow'
  layer.setAttribute('aria-hidden', 'true')
  layer.innerHTML = '<span class="page-glow__a"></span><span class="page-glow__b"></span>'
  document.body.prepend(layer)
  const [glowA, glowB] = layer.children
  let frame = 0
  function update() {
    frame = 0
    if (prefersReducedMotion()) return
    const vh = window.innerHeight || 1
    // s: screens scrolled. Sines keep the lights swaying on screen however long the page is.
    const s = window.scrollY / vh
    glowA.style.transform = `translate3d(${(Math.sin(s * 0.9) * -30).toFixed(2)}vw, ${(Math.sin(s * 0.6) * 35).toFixed(2)}vh, 0)`
    glowB.style.transform = `translate3d(${(Math.sin(s * 0.7) * 35).toFixed(2)}vw, ${(Math.sin(s * 1.1) * -30).toFixed(2)}vh, 0)`
    for (const el of document.querySelectorAll('[data-glow]')) {
      const rect = el.getBoundingClientRect()
      const p = el.dataset.glow === 'end'
        ? Math.min(1.5, Math.max(0, (rect.bottom - vh) / vh))
        : Math.min(3, Math.max(0, -rect.top / vh))
      el.style.setProperty('--gp', p.toFixed(4))
    }
  }
  const schedule = () => { if (!frame) frame = requestAnimationFrame(update) }
  window.addEventListener('scroll', schedule, { passive: true })
  window.addEventListener('resize', schedule, { passive: true })
  // a new route brings new elements; they are measured on the next frame after they mount
  const observer = new MutationObserver(schedule)
  observer.observe(document.getElementById('root') ?? document.body, { childList: true, subtree: true })
  schedule()
  return () => {
    window.removeEventListener('scroll', schedule)
    window.removeEventListener('resize', schedule)
    observer.disconnect()
    cancelAnimationFrame(frame)
    layer.remove()
  }
}

// A route change inside a View Transition: the elements named in CSS (the clicked card's picture and
// title) travel to their place on the new page. Without the API, or under reduced motion, it is a
// plain navigation.
export function navigateWithTransition(navigate, to, options) {
  if (typeof document === 'undefined' || !document.startViewTransition || prefersReducedMotion()) {
    navigate(to, options)
    return
  }
  document.startViewTransition(() => {
    flushSync(() => navigate(to, options))
  })
}

// A plain left click with no modifier, which a client-side navigation may take over.
export function isPlainClick(event) {
  return event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey && !event.defaultPrevented
}
