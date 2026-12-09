import { Suspense, lazy, useState } from 'react'
import { Link } from 'react-router-dom'
import useMapEvents from '../hooks/useMapEvents.js'
import { formatEventCount } from '../utils/eventDate.js'

// Leaflet needs a browser (it reads `window` when it loads), so the map comes in its own chunk.
const EventsMap = lazy(() => import('./EventsMap.jsx'))

// A link to the list: on the home page it is a jump down the page, elsewhere a route.
function ListLink({ href, children, ...rest }) {
  return href.startsWith('#') ? <a href={href} {...rest}>{children}</a> : <Link to={href} {...rest}>{children}</Link>
}

/*
  The list's events on a map of Cluj (FE-04), used by /harta and by the home page. It is given the
  feed's own filters (`apiFilters`), so it shows exactly the events the list shows, those in the
  visible area; moving or zooming asks the API again with the new area (bbox). `children` (the
  filters, on /harta) sit between the heading and the map. `embedded`: a map inside a longer page,
  which the wheel and a phone's swipe scroll past instead of moving.
*/
export default function EventsMapPanel({
  apiFilters, filtered, onClearFilters, listHref, title, titleAs: Title = 'h2', titleId, action, embedded = false, children,
}) {
  const [bbox, setBbox] = useState(null)
  const { status, events, total, complete, error, pending, coverage, reload } = useMapEvents(apiFilters, bbox)

  let countText = 'Se încarcă harta…'
  if (pending && status === 'success') countText = 'Se caută în zona hărții…'
  else if (status === 'success') countText = `${formatEventCount(total)} în zona hărții`
  else if (status === 'error') countText = ''

  const showEmpty = status === 'success' && !pending && total === 0
  const showError = status === 'error' && !pending

  return (
    <>
      <div className="events-head map-head">
        <Title id={titleId} className="section__title events-head__title">{title}</Title>
        <div className="events-meta">
          <p className="events-count" aria-live="polite">{countText}</p>
          {action}
        </div>
      </div>

      {children}

      <div className={`map-frame ${embedded ? 'map-frame--embedded' : ''} ${pending ? 'is-pending' : ''}`} aria-busy={pending || status === 'loading'}>
        <Suspense fallback={<div className="map-frame__placeholder" role="status">Se încarcă harta…</div>}>
          <EventsMap events={events} onBoundsChange={setBbox} embedded={embedded} />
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
            {filtered && <button type="button" className="btn btn--secondary btn--sm" onClick={onClearFilters}>Șterge filtrele</button>}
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
            : {coverage.missing === 1 ? 'îl găsești' : 'le găsești'} în <ListLink href={listHref}>listă</ListLink>.
          </p>
        )}
      </div>
    </>
  )
}
