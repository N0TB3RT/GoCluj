import { useCallback, useEffect, useState } from 'react'
import { fetchAllEvents, fetchEvents } from '../api/events.js'

// The whole world as a bbox: the API's bbox filter skips events without coordinates, so this counts
// the events that can be placed on a map at all.
const WORLD = '-180,-90,180,90'

function withParam(filters, key, value) {
  const params = new URLSearchParams(filters)
  params.set(key, value)
  return params
}

/*
  The map's events: every event that matches the feed's filters (`filters`, the same URL parameters
  the list sends) inside the visible area (`bbox`). The map asks again after each move or zoom; while
  it waits, the pins it already shows stay, so nothing flickers. `coverage` says how many of the
  list's events have no location and so cannot be on any map.
*/
export default function useMapEvents(filters, bbox) {
  const query = filters.toString()
  const [state, setState] = useState({ status: 'loading', events: [], total: 0, complete: true, error: null, key: null })
  const [coverage, setCoverage] = useState(null)
  const [attempt, setAttempt] = useState(0)
  const key = bbox ? `${query}|${bbox}|${attempt}` : null

  useEffect(() => {
    if (!key) return undefined
    const controller = new AbortController()
    fetchAllEvents({ filters: withParam(query, 'bbox', bbox), signal: controller.signal }).then(
      (result) => {
        if (!controller.signal.aborted) setState({ status: 'success', ...result, error: null, key })
      },
      (error) => {
        if (!controller.signal.aborted) {
          setState((current) => ({ ...current, status: 'error', error: error.message, key }))
        }
      },
    )
    return () => controller.abort()
  }, [key, query, bbox])

  useEffect(() => {
    const controller = new AbortController()
    const count = (params) => fetchEvents({ limit: 1, filters: params, signal: controller.signal }).then((page) => page.total)
    Promise.all([count(query), count(withParam(query, 'bbox', WORLD))]).then(
      ([listed, located]) => {
        if (!controller.signal.aborted) setCoverage({ query, listed, missing: Math.max(0, listed - located) })
      },
      () => {},
    )
    return () => controller.abort()
  }, [query, attempt])

  const reload = useCallback(() => setAttempt((value) => value + 1), [])
  return {
    ...state,
    // a request for the current filters and area is under way
    pending: Boolean(key) && state.key !== key,
    coverage: coverage?.query === query ? coverage : null,
    reload,
  }
}
