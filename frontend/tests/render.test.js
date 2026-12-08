import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'
import { normalizeEvent } from '../src/api/events.js'

let server
let EventsList
let EventDetail
let GoClujApp
before(async () => {
  server = await createServer({ server: { middlewareMode: true, watch: null, hmr: false }, appType: 'custom' })
  EventsList = (await server.ssrLoadModule('/src/components/EventsList.jsx')).default
  EventDetail = (await server.ssrLoadModule('/src/components/EventDetail.jsx')).default
  GoClujApp = (await server.ssrLoadModule('/src/GoClujApp.jsx')).default
})
after(async () => { await server?.close() })

const inRouter = (element) => renderToStaticMarkup(createElement(MemoryRouter, null, element))
const render = (props) => inRouter(createElement(EventsList, { events: [], onRetry() {}, ...props }))
const renderDetail = (props) => inRouter(createElement(EventDetail, { onRetry() {}, ...props }))
const renderFeed = (initialEntries) => renderToStaticMarkup(
  createElement(MemoryRouter, { initialEntries }, createElement(GoClujApp)),
)
const rawEvent = {
  id: 12, source_name: 'LiveTickets', source_url: 'https://www.livetickets.ro/bilete/x', title: 'Balul',
  description: 'Line one\n\nLine two', start_at: '2026-11-12T21:00:00+02:00', end_at: '2026-11-13T05:00:00+02:00',
  venue: { name: 'MATTER', address: 'Str. Universității 3' }, price_text: '30 - 35 RON', is_free: false,
  image_url: 'https://cdn.example/x.jpg',
}
const events = (overrides = {}) => [normalizeEvent({ ...rawEvent, ...overrides })]

test('loading is visible while awaiting events', () => {
  const html = render({ status: 'loading' })
  assert.match(html, /role="status"/)
  assert.match(html, /Se încarcă evenimentele/)
  assert.doesNotMatch(html, /Nu sunt evenimente/)
})

test('error state explains the failure and exposes retry', () => {
  const html = render({ status: 'error', error: 'HTTP 405' })
  assert.match(html, /role="alert"/)
  assert.match(html, /HTTP 405/)
  assert.match(html, /Încearcă din nou/)
})

test('successful empty response gets a separate empty state', () => {
  assert.match(render({ status: 'success' }), /Nu sunt evenimente disponibile/)
})

test('feed search input initializes from q in the URL', () => {
  const html = renderFeed(['/?q=teatru&category=party'])
  assert.match(html, /<label[^>]*for="event-search"[^>]*>Caută evenimente<\/label>/)
  assert.match(html, /<input[^>]*id="event-search"[^>]*value="teatru"/)
})

test('home page shows the map under the list, in place of the sources section', () => {
  const html = renderFeed(['/?q=teatru'])
  assert.match(html, /<section id="harta"[^>]*aria-labelledby="map-heading"/)
  assert.match(html, /<h2 id="map-heading"[^>]*>Evenimentele pe hartă<\/h2>/)
  assert.match(html, /href="\/harta\?q=teatru"[^>]*>.*Deschide harta mare/)
  assert.ok(html.indexOf('id="evenimente"') < html.indexOf('id="harta"'))
  assert.doesNotMatch(html, /id="surse"|De unde vin evenimentele/)
})

test('card renders the required fields, source label, date range and detail link', () => {
  const html = render({ status: 'success', events: events() })
  for (const expected of [
    'Balul', '12 noiembrie 2026 la 21:00 – 13 noiembrie 2026 la 05:00', 'MATTER', '30 - 35 RON',
    'LiveTickets', 'href="/evenimente/12"', 'href="https://www.livetickets.ro/bilete/x"', 'rel="noopener noreferrer"',
  ]) {
    assert.ok(html.includes(expected), expected)
  }
})

test('card renders a lazy image when there is a url and a placeholder when there is not', () => {
  const withImage = render({ status: 'success', events: events() })
  assert.match(withImage, /<img src="https:\/\/cdn\.example\/x\.jpg"/)
  for (const attribute of ['loading="lazy"', 'decoding="async"', 'alt=""', 'referrerPolicy="no-referrer"']) {
    assert.ok(withImage.includes(attribute), attribute)
  }
  assert.doesNotMatch(withImage, /data-placeholder/)
  assert.doesNotMatch(withImage, /width="800"|height="450"/)
  assert.match(withImage, /<img class="event-media-backdrop" src="https:\/\/cdn\.example\/x\.jpg" alt="" aria-hidden="true" loading="lazy"/)
  assert.equal(withImage.match(/cdn\.example\/x\.jpg/g).length, 2)

  const without = render({ status: 'success', events: events({ image_url: null }) })
  assert.match(without, /data-placeholder="true"/)
  assert.match(without, /gocluj-white\.svg/)
  assert.doesNotMatch(without, /cdn\.example/)
  assert.doesNotMatch(without, /event-media-backdrop/)
  assert.match(without, /<img src="\/images\/gocluj-white\.svg" alt="" width="165" height="44" aria-hidden="true"\/>/)
})

test('card falls back to Cluj-Napoca without a source name and omits the link without an id', () => {
  const html = render({ status: 'success', events: events({ source_name: null, id: null }) })
  assert.match(html, /Cluj-Napoca/)
  assert.doesNotMatch(html, /href="\/evenimente/)
})

test('load more button appears only while more events exist and shows a loading state', () => {
  assert.doesNotMatch(render({ status: 'success', events: events(), hasMore: false }), /Încarcă mai multe/)
  assert.match(render({ status: 'success', events: events(), hasMore: true }), /Încarcă mai multe/)
  const loading = render({ status: 'success', events: events(), hasMore: true, loadingMore: true })
  assert.match(loading, /disabled/)
  assert.match(loading, /Se încarcă…/)
})

test('incomplete records render gracefully and untrusted titles stay text', () => {
  const html = render({ status: 'success', events: [normalizeEvent({ id: 1, title: '<script>alert(1)</script>', source_url: 'javascript:alert(1)' })] })
  assert.match(html, /Data va fi anunțată/)
  assert.match(html, /Locație neprecizată/)
  assert.match(html, /Preț neprecizat/)
  assert.match(html, /Sursa originală nu este disponibilă/)
  assert.doesNotMatch(html, /<script>|href="javascript:/)
})

test('detail page shows all fields, the ticket button and a back link', () => {
  const html = renderDetail({ status: 'success', event: events()[0] })
  for (const expected of [
    '← Înapoi la evenimente', 'Balul', '12 noiembrie 2026 la 21:00 – 13 noiembrie 2026 la 05:00', 'MATTER',
    'Str. Universității 3', '30 - 35 RON', 'LiveTickets', 'Bilete / Vezi sursa', 'target="_blank"',
    'rel="noopener noreferrer"', 'filă nouă', 'href="https://www.livetickets.ro/bilete/x"', 'Line one\n\nLine two',
  ]) {
    assert.ok(html.includes(expected), expected)
  }
})

test('the main action reads "Bilete / Vezi sursa" and says where it opens', () => {
  const html = renderDetail({ status: 'success', event: events()[0] })
  assert.match(html, /<a class="btn btn--primary btn--lg btn--ticket" href="https:\/\/www\.livetickets\.ro\/bilete\/x" target="_blank" rel="noopener noreferrer" aria-label="Bilete \/ Vezi sursa: se deschide LiveTickets \(filă nouă\)"><span>Bilete \/ Vezi sursa<\/span>/)
  assert.match(html, /Se deschide pe LiveTickets, într-o filă nouă\./)
  const unnamed = renderDetail({ status: 'success', event: events({ source_name: null })[0] })
  assert.match(unnamed, /Se deschide pe site-ul sursei/)
  const noSource = renderDetail({ status: 'success', event: events({ source_url: null })[0] })
  assert.doesNotMatch(noSource, /btn--ticket/)
  assert.match(noSource, /Sursa originală nu este disponibilă/)
})

test('the detail page reads in order: facts, price and ticket, then description and map', () => {
  const html = renderDetail({ status: 'success', event: events({ venue: { ...rawEvent.venue, lat: 46.77, lng: 23.59 } })[0] })
  const at = (text) => html.indexOf(text)
  for (const text of ['Când', 'Unde', 'Preț', 'Bilete / Vezi sursa', 'Despre eveniment', 'Pe hartă']) assert.ok(at(text) > -1, text)
  assert.ok(at('Când') < at('Preț') && at('Preț') < at('Bilete / Vezi sursa'))
  assert.ok(at('Bilete / Vezi sursa') < at('Despre eveniment') && at('Despre eveniment') < at('Pe hartă'))
  // the source is named once above the title and on the button's note, not again as a fact
  assert.doesNotMatch(html, /<dt>Sursă<\/dt>/)
})

test('the detail page shows a mini-map only when the venue has coordinates', () => {
  const located = renderDetail({ status: 'success', event: events({ venue: { ...rawEvent.venue, lat: 46.77, lng: 23.59 } })[0] })
  assert.match(located, /data-minimap="true"/)
  assert.match(located, /Pe hartă<\/h2>/)
  assert.match(located, /href="https:\/\/www\.openstreetmap\.org\/\?mlat=46\.77&amp;mlon=23\.59#map=17\/46\.77\/23\.59"/)
  for (const venue of [rawEvent.venue, { ...rawEvent.venue, lat: 46.77 }, { ...rawEvent.venue, lat: '46.77', lng: '23.59' }]) {
    assert.doesNotMatch(renderDetail({ status: 'success', event: events({ venue })[0] }), /data-minimap/)
  }
})

test('a card shows what it opens and a separate ticket button to the source', () => {
  const html = render({ status: 'success', events: events() })
  assert.match(html, /class="event-card__more" aria-hidden="true">Detalii/)
  assert.match(html, /<a class="btn btn--secondary btn--sm event-ticket" href="https:\/\/www\.livetickets\.ro\/bilete\/x" target="_blank" rel="noopener noreferrer" aria-label="Bilete: Balul, pe LiveTickets \(filă nouă\)"><span>Bilete<\/span>/)
  // without an id there is no GoCluj page, so no "Detalii" either
  assert.doesNotMatch(render({ status: 'success', events: events({ id: null }) }), /Detalii/)
})

test('an empty filtered list offers to clear the filters; pending results dim the list', () => {
  const empty = render({ status: 'success', events: [], filtered: true })
  assert.match(empty, /Nu am găsit evenimente pentru filtrele alese/)
  assert.match(empty, /Șterge filtrele/)
  assert.doesNotMatch(empty, /Nu sunt evenimente disponibile/)
  const pending = render({ status: 'success', events: events(), pending: true })
  assert.match(pending, /class="event-grid is-pending" aria-busy="true"/)
})

test('detail page prefers image_url_large and falls back to image_url', () => {
  const large = renderDetail({ status: 'success', event: events({ image_url_large: 'https://cdn.example/x_ZOOM.jpg' })[0] })
  // Count <img> tags only: React also emits a <link rel="preload"> for eager images.
  assert.equal(large.match(/<img[^>]*src="https:\/\/cdn\.example\/x_ZOOM\.jpg"/g).length, 2)
  assert.doesNotMatch(large, /cdn\.example\/x\.jpg/)
  assert.match(large, /event-media-backdrop/)
  assert.match(large, /loading="eager"/)

  const fallback = renderDetail({ status: 'success', event: events({ image_url_large: null })[0] })
  assert.equal(fallback.match(/<img[^>]*src="https:\/\/cdn\.example\/x\.jpg"/g).length, 2)
  assert.doesNotMatch(fallback, /ZOOM/)
})

test('detail description is escaped text, never HTML', () => {
  const html = renderDetail({ status: 'success', event: events({ description: 'Hi <script>alert(1)</script> <b>x</b>' })[0] })
  assert.doesNotMatch(html, /<script>|<b>/)
  assert.match(html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/)
})

test('detail page has loading, error with retry and 404 states', () => {
  assert.match(renderDetail({ status: 'loading' }), /Se încarcă evenimentele/)
  const error = renderDetail({ status: 'error', error: 'HTTP 500' })
  assert.match(error, /role="alert"/)
  assert.match(error, /HTTP 500/)
  assert.match(error, /Încearcă din nou/)
  const missing = renderDetail({ status: 'not-found' })
  assert.match(missing, /Evenimentul nu a fost găsit\./)
  assert.match(missing, /href="\/#evenimente"/)
})
