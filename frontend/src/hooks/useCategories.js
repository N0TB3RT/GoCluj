import { useEffect, useState } from 'react'
import { fetchCategories } from '../api/events.js'

// The filter chips' categories, fetched once. Until they arrive, or when the API has no category slugs
// or cannot be reached, the list is empty and the category chips are left out.
export default function useCategories() {
  const [state, setState] = useState({ categories: [], filtersReady: false })
  useEffect(() => {
    const controller = new AbortController()
    fetchCategories({ signal: controller.signal }).then(
      (result) => { if (!controller.signal.aborted) setState(result) },
      () => {},
    )
    return () => controller.abort()
  }, [])
  return state
}
