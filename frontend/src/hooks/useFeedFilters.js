import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { applyFilters, filtersToParams, hasFilters, readFilters } from '../utils/eventFilters.js'
import useCategories from './useCategories.js'

/*
  The list's filters, read from the page URL: the feed and the map both use this, so the same URL
  shows the same events in both. `apiFilters` is what goes to GET /api/events.
*/
export default function useFeedFilters() {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = useMemo(() => readFilters(searchParams), [searchParams])
  const { categories } = useCategories()
  // Only the categories the API knows are sent: an unknown slug would be answered with HTTP 422.
  const apiFilters = useMemo(() => {
    const known = new Set(categories.map((category) => category.slug))
    return filtersToParams({ ...filters, category: known.size ? filters.category.filter((slug) => known.has(slug)) : filters.category })
  }, [filters, categories])

  const updateFilters = useCallback((patch) => {
    setSearchParams((current) => applyFilters(current, patch), { replace: true, preventScrollReset: true })
  }, [setSearchParams])
  const clearFilters = useCallback(() => {
    setSearchParams(new URLSearchParams(), { replace: true, preventScrollReset: true })
  }, [setSearchParams])

  const query = filtersToParams(filters).toString()
  return {
    filters, apiFilters, categories, updateFilters, clearFilters,
    filtered: hasFilters(filters),
    // the filters as a "?…" suffix, to carry them between the list and the map
    search: query ? `?${query}` : '',
  }
}
