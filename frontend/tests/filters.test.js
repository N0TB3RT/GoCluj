import assert from 'node:assert/strict'
import test from 'node:test'
import { fetchAllEvents, fetchCategories, fetchEvents, normalizeEvent } from '../src/api/events.js'
import { applyFilters, filtersToParams, hasFilters, readFilters, toggleCategory } from '../src/utils/eventFilters.js'

const params = (query) => new URLSearchParams(query)

test('readFilters keeps only what the API accepts', () => {
  const filters = readFilters(params('q=%20jazz%20&category=concert&category=Bad%20Slug&category=concert&when=tomorrow&free=yes&date_from=2026-12-32'))
  assert.deepEqual(filters, { q: 'jazz', category: ['concert'], when: null, dateFrom: null, dateTo: null, free: false })
  assert.equal(readFilters(params(`q=${'a'.repeat(250)}`)).q.length, 200)
  assert.equal(readFilters(params('free=true')).free, true)
})

test('when= wins over a date range, and a reversed range is put in order', () => {
  assert.deepEqual(readFilters(params('when=weekend&date_from=2026-12-10')), { q: '', category: [], when: 'weekend', dateFrom: null, dateTo: null, free: false })
  const range = readFilters(params('date_from=2026-12-20&date_to=2026-12-10'))
  assert.equal(range.dateFrom, '2026-12-10')
  assert.equal(range.dateTo, '2026-12-20')
})

test('filters are written in one fixed order, only when set', () => {
  assert.equal(filtersToParams(readFilters(params(''))).toString(), '')
  const written = filtersToParams({ q: 'teatru', category: ['concert', 'party'], when: null, dateFrom: '2026-12-10', dateTo: null, free: true })
  assert.equal(written.toString(), 'q=teatru&category=concert&category=party&date_from=2026-12-10&free=true')
})

test('applyFilters patches the URL: a preset clears the range, a range clears the preset', () => {
  const start = params('q=jazz&date_from=2026-12-10&date_to=2026-12-12')
  assert.equal(applyFilters(start, { when: 'today', dateFrom: null, dateTo: null }).toString(), 'q=jazz&when=today')
  assert.equal(applyFilters(params('when=today'), { when: null, dateFrom: '2026-12-24' }).toString(), 'date_from=2026-12-24')
  assert.equal(applyFilters(params('q=jazz&free=true'), { q: '' }).toString(), 'free=true')
})

test('hasFilters and toggleCategory', () => {
  assert.equal(hasFilters(readFilters(params(''))), false)
  assert.equal(hasFilters(readFilters(params('free=true'))), true)
  const filters = readFilters(params('category=concert'))
  assert.deepEqual(toggleCategory(filters, 'party'), ['concert', 'party'])
  assert.deepEqual(toggleCategory(filters, 'concert'), [])
})

function jsonFetch(body, calls = []) {
  return async (url) => {
    calls.push(url)
    return { ok: true, status: 200, json: async () => body }
  }
}

test('fetchEvents sends only the agreed filter parameters, then the page', async () => {
  const calls = []
  await fetchEvents({
    filters: params('q=jazz&category=concert&category=party&foo=bar&when=today&free=true'),
    offset: 20,
    baseUrl: '',
    fetchImpl: jsonFetch({ items: [], total: 0 }, calls),
  })
  assert.deepEqual(calls, ['/api/events?q=jazz&category=concert&category=party&when=today&free=true&limit=20&offset=20'])
})

test('fetchCategories says whether the API filters: categories without slugs mean it does not', async () => {
  const old = await fetchCategories({ baseUrl: '', fetchImpl: jsonFetch([{ id: 1, name: 'Party' }, { id: 2, name: 'Sport' }]) })
  assert.deepEqual(old, { categories: [], filtersReady: false })
  const ready = await fetchCategories({ baseUrl: '', fetchImpl: jsonFetch([{ id: 1, slug: 'party', name: 'Party' }, { id: 6, slug: 'concert', name: 'Concert' }]) })
  assert.deepEqual(ready, { categories: [{ slug: 'party', name: 'Party' }, { slug: 'concert', name: 'Concert' }], filtersReady: true })
  await assert.rejects(fetchCategories({ baseUrl: '', fetchImpl: jsonFetch({ items: [] }) }), /categorii/)
})

test('normalizeEvent marks free events only on an explicit is_free', () => {
  assert.equal(normalizeEvent({ id: 1, is_free: true }).isFree, true)
  assert.equal(normalizeEvent({ id: 1, is_free: null }).isFree, false)
  assert.equal(normalizeEvent({ id: 1 }).isFree, false)
})

test('the map adds bbox to the same filters, and reads all the pages it needs', async () => {
  const calls = []
  const page = (offset, count) => ({ items: Array.from({ length: count }, (_, i) => ({ id: offset + i, title: 'x', venue: { lat: 46.77, lng: 23.59 } })), total: 230 })
  const fetchImpl = async (url) => {
    calls.push(url)
    const offset = Number(new URL(url, 'http://x').searchParams.get('offset'))
    return { ok: true, status: 200, json: async () => page(offset, offset < 200 ? 100 : 30) }
  }
  const result = await fetchAllEvents({ filters: params('when=weekend&category=concert&bbox=23.5,46.7,23.7,46.8'), baseUrl: '', fetchImpl })
  assert.deepEqual(calls, [0, 100, 200].map((offset) => `/api/events?category=concert&when=weekend&bbox=23.5%2C46.7%2C23.7%2C46.8&limit=100&offset=${offset}`))
  assert.equal(result.events.length, 230)
  assert.equal(result.complete, true)

  const capped = await fetchAllEvents({ filters: params(''), baseUrl: '', fetchImpl, maxPages: 1 })
  assert.deepEqual([capped.events.length, capped.total, capped.complete], [100, 230, false])
})

test('normalizeEvent keeps a location only as a finite lat/lng pair', () => {
  const at = (venue) => { const { lat, lng } = normalizeEvent({ id: 1, venue }); return [lat, lng] }
  assert.deepEqual(at({ lat: 46.77, lng: 23.59 }), [46.77, 23.59])
  assert.deepEqual(at({ lat: 0, lng: 0 }), [0, 0])
  for (const venue of [{}, { lat: 46.77 }, { lat: '46.77', lng: '23.59' }, { lat: 91, lng: 23 }, { lat: 46, lng: Infinity }, { lat: null, lng: null }]) {
    assert.deepEqual(at(venue), [null, null], JSON.stringify(venue))
  }
})
