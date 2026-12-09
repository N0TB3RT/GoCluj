import { useEffect, useState } from 'react'
import { fetchEvent } from '../api/events.js'

const loadingState = { status: 'loading', event: null, error: null }

// Loads one event. Mount it with `key={id}` so a different id starts from a fresh state.
// `initialEvent` (the card's own data, passed in router state) is shown at once while the request
// refreshes it, so the page answers the click immediately; a failed refresh keeps it on screen.
export default function useEvent(id, initialEvent = null) {
  const seed = initialEvent && String(initialEvent.id) === String(id) ? initialEvent : null
  const [state, setState] = useState(seed ? { status: 'success', event: seed, error: null } : loadingState)
  const [request, setRequest] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    fetchEvent(id, { signal: controller.signal }).then(
      (event) => {
        if (!controller.signal.aborted) setState({ status: 'success', event, error: null })
      },
      (error) => {
        if (controller.signal.aborted) return
        setState((current) => {
          if (error.code === 'not-found') return { status: 'not-found', event: null, error: error.message }
          // keep what is already on screen; only an empty page turns into the error state
          return current.status === 'success' ? current : { status: 'error', event: null, error: error.message }
        })
      },
    )
    return () => controller.abort()
  }, [id, request])

  function reload() {
    setState(loadingState)
    setRequest((value) => value + 1)
  }

  return { ...state, reload }
}
