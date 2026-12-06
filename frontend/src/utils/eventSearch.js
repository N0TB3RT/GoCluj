export function withEventSearch(searchParams, query) {
  const next = new URLSearchParams(searchParams)
  if (query) next.set('q', query)
  else next.delete('q')
  return next
}
