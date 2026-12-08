import { Suspense, lazy, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import EventFilters from './components/EventFilters.jsx'
import { ListIcon } from './components/Icons.jsx'
import SiteFooter from './components/SiteFooter.jsx'
import SiteHeader from './components/SiteHeader.jsx'
import useFeedFilters from './hooks/useFeedFilters.js'
import useMapEvents from './hooks/useMapEvents.js'
import { formatEventCount } from './utils/eventDate.js'

// Leaflet needs a browser (it reads `window` when it loads), so the map comes in its own chunk.
const EventsMap = lazy(() => import('./components/EventsMap.jsx'))

/*
  FE-04: the list's events on a map of Cluj. The filters are the list's own (same URL parameters, same
  component), so /harta?when=weekend shows on the map exactly the events /?when=weekend lists, the
  ones in the visible area. Moving or zooming asks the API again with the new area (bbox).
*/
export default function MapPage() {
  const { filters, apiFilters, categories, updateFilters, clearFilters, filtered, search } = useFeedFilters()
  const [bbox, setBbox] = useState(null)
  const { status, events, total, complete, error, pending, coverage, reload } = useMapEvents(apiFilters, bbox)

  useEffect(() => {
    const previous = document.title
    document.title = 'Harta evenimentelor · GoCluj'
    return () => { document.title = previous }
  }, [])

  let countText = 'Se încarcă harta…'
  if (pending && status === 'success') countText = 'Se caută în zona hărții…'
  else if (status === 'success') countText = `${formatEventCount(total)} în zona hărții`
  else if (status === 'error') countText = ''

  const showEmpty = status === 'success' && !pending && total === 0
  const showError = status === 'error' && !pending

  return (
    <>
      <SiteHeader skipTo="#harta" />
      <main id="harta" tabIndex={-1} className="map-shell">
        <div className="wrap">
          <div className="events-head map-head">
            <h1 className="section__title events-head__title">Harta evenimentelor</h1>
            <div className="events-meta">
              <p className="events-count" aria-live="polite">{countText}</p>
              <Link className="text-btn btn--map" to={`/${search}#evenimente`}>
                <ListIcon /> <span>Vezi lista</span>
              </Link>
            </div>
          </div>

          <EventFilters categories={categories} filters={filters} onChange={updateFilters} onClear={clearFilters} />

          <div className={`map-frame ${pending ? 'is-pending' : ''}`} aria-busy={pending || status === 'loading'}>
            <Suspense fallback={<div className="map-frame__placeholder" role="status">Se încarcă harta…</div>}>
              <EventsMap events={events} onBoundsChange={setBbox} />
            </Suspense>

            {showError && (
              <div className="map-overlay" role="alert">
                <p className="map-overlay__title">Nu am putut încărca evenimentele.</p>
                <p>{error}</p>
                <button type="button" className="btn btn--primary btn--sm" onClick={reload}>Încearcă din nou</button>
              </div>
            )}
            {showEmpty && (
              <div className="map-overlay" role="status">
                <p className="map-overlay__title">
                  {filtered ? 'Niciun eveniment pentru filtrele alese în zona asta.' : 'Niciun eveniment în zona asta.'}
                </p>
                <p>Mută sau micșorează harta{filtered ? ', ori schimbă filtrele' : ''}.</p>
                {filtered && <button type="button" className="btn btn--secondary btn--sm" onClick={clearFilters}>Șterge filtrele</button>}
              </div>
            )}
          </div>

          <div className="map-notes">
            {!complete && status === 'success' && (
              <p>Harta arată primele {events.length} din {total}. Mărește harta pe o zonă mai mică ca să le vezi pe toate.</p>
            )}
            {coverage?.missing > 0 && (
              <p>
                {coverage.missing === 1
                  ? 'Un eveniment din listă nu are încă o adresă găsită pe hartă'
                  : `${formatEventCount(coverage.missing)} din listă nu au încă o adresă găsită pe hartă`}
                : {coverage.missing === 1 ? 'îl găsești' : 'le găsești'} în <Link to={`/${search}#evenimente`}>listă</Link>.
              </p>
            )}
          </div>
        </div>
      </main>
      <SiteFooter />
    </>
  )
}
