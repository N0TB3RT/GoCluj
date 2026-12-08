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
