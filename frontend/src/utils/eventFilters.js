// The list's filters live in the page URL (?q=…&when=weekend&category=concert&free=true), so a filtered
// list can be shared and survives a reload. These helpers read them back, dropping anything the API
// would answer with HTTP 422, and write them in one fixed order.

const DATE = /^\d{4}-\d{2}-\d{2}$/
const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
export const WHEN_VALUES = ['today', 'weekend']
export const SEARCH_MAX_LENGTH = 200

export function readFilters(params) {
  const source = new URLSearchParams(params)
  const q = (source.get('q') ?? '').trim().slice(0, SEARCH_MAX_LENGTH)
  const category = [...new Set(source.getAll('category').filter((slug) => SLUG.test(slug)))]
  const when = WHEN_VALUES.includes(source.get('when')) ? source.get('when') : null
  // when= and a date range cannot be combined: the preset wins
  let dateFrom = when ? null : validDate(source.get('date_from'))
  let dateTo = when ? null : validDate(source.get('date_to'))
  if (dateFrom && dateTo && dateFrom > dateTo) [dateFrom, dateTo] = [dateTo, dateFrom]
  const free = source.get('free') === 'true'
  return { q, category, when, dateFrom, dateTo, free }
}

function validDate(value) {
  if (!value || !DATE.test(value)) return null
  const date = new Date(`${value}T00:00:00Z`)
  return Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== value ? null : value
}

export function filtersToParams(filters) {
  const params = new URLSearchParams()
  if (filters.q) params.set('q', filters.q)
  for (const slug of filters.category ?? []) params.append('category', slug)
  if (filters.when) params.set('when', filters.when)
  else {
    if (filters.dateFrom) params.set('date_from', filters.dateFrom)
    if (filters.dateTo) params.set('date_to', filters.dateTo)
  }
  if (filters.free) params.set('free', 'true')
  return params
}

// The filters with `patch` applied, read back through readFilters so the result is always valid.
export function applyFilters(params, patch) {
  return filtersToParams(readFilters(filtersToParams({ ...readFilters(params), ...patch })))
}

export function hasFilters(filters) {
  return Boolean(filters.q || filters.category.length || filters.when || filters.dateFrom || filters.dateTo || filters.free)
}

export function toggleCategory(filters, slug) {
  return filters.category.includes(slug)
    ? filters.category.filter((item) => item !== slug)
    : [...filters.category, slug]
}
