import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchEvents } from '../api/events.js'

// firstNew: the index of the first event of the page that arrived last (the list staggers those in).
// query: the filters the shown list answers; while it differs from the current filters the new list is
// on its way, and the old one stays on screen, dimmed (`pending`), instead of a loading screen.
const initialState = { status: 'loading', events: [], total: 0, error: null, loadingMore: false, loadMoreError: null, firstNew: 0, query: null }

export default function useEvents(filters = new URLSearchParams()) {
  const [state, setState] = useState(initialState)
  const [request, setRequest] = useState(0)
  const moreController = useRef(null)
  const filterQuery = new URLSearchParams(filters).toString()

  useEffect(() => {
    const controller = new AbortController()
    fetchEvents({ filters: new URLSearchParams(filterQuery), signal: controller.signal }).then(
      ({ events, total }) => {
        if (!controller.signal.aborted) setState({ ...initialState, status: 'success', events, total, query: filterQuery })
      },
      (error) => {
        if (!controller.signal.aborted) setState({ ...initialState, status: 'error', error: error.message, query: filterQuery })
      },
    )
    return () => {
      controller.abort()
      moreController.current?.abort()
    }
  }, [request, filterQuery])

  const { status, events, total, loadingMore } = state
  const pending = status !== 'loading' && state.query !== filterQuery
  const hasMore = status === 'success' && !pending && events.length < total

  const loadMore = useCallback(() => {
    if (!hasMore || loadingMore) return
    const controller = new AbortController()
    moreController.current = controller
    setState((current) => ({ ...current, loadingMore: true, loadMoreError: null }))
    fetchEvents({ filters: new URLSearchParams(filterQuery), offset: events.length, signal: controller.signal }).then(
      (page) => {
        if (controller.signal.aborted) return
        setState((current) => {
          const known = new Set(current.events.map((event) => event.key))
          const added = page.events.filter((event) => !known.has(event.key))
          // An empty page means the list shrank on the server; stop offering more.
          const nextTotal = page.events.length === 0 ? current.events.length : page.total
          return { ...current, events: [...current.events, ...added], total: nextTotal, loadingMore: false, firstNew: current.events.length }
        })
      },
      (error) => {
        if (!controller.signal.aborted) setState((current) => ({ ...current, loadingMore: false, loadMoreError: error.message }))
      },
    )
  }, [hasMore, loadingMore, events.length, filterQuery])

  function reload() {
    moreController.current?.abort()
    setState(initialState)
    setRequest((value) => value + 1)
  }

  return { ...state, pending, hasMore, loadMore, reload }
}
