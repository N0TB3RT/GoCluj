import { Suspense, lazy } from 'react'
import { Link } from 'react-router-dom'
import { formatEventDateRange, startsToday } from '../utils/eventDate.js'
import EventImage from './EventImage.jsx'
import { ExternalIcon } from './Icons.jsx'
import LoadingScreen from './LoadingScreen.jsx'

function BackLink() {
  return (
    <Link className="text-btn back-link" to="/#evenimente">← Înapoi la evenimente</Link>
  )
}

// The page's one main action, worded the same on every event; the line under it says where it leads.
const TICKET_LABEL = 'Bilete / Vezi sursa'
const sourceSite = (event) => event.sourceName ?? 'site-ul sursei'

// Leaflet needs a browser, so the mini-map loads on its own; until then a quiet frame holds its place.
const EventMiniMap = lazy(() => import('./EventMiniMap.jsx'))

function EventLocation({ event }) {
  if (event.lat === null || event.lng === null) return null
  const osm = `https://www.openstreetmap.org/?mlat=${event.lat}&mlon=${event.lng}#map=17/${event.lat}/${event.lng}`
  return (
    <section className="detail-location" aria-labelledby="detail-location-title">
      <h2 id="detail-location-title" className="detail-location__title">Unde</h2>
      <div className="mini-map-frame" data-minimap="true">
        <Suspense fallback={<div className="mini-map mini-map--placeholder" aria-hidden="true" />}>
          <EventMiniMap lat={event.lat} lng={event.lng} title={event.venueName} />
        </Suspense>
      </div>
      <p className="detail-location__foot">
        <span>{event.venueName}{event.venueAddress ? `, ${event.venueAddress}` : ''}</span>
        <a className="text-btn" href={osm} target="_blank" rel="noopener noreferrer" aria-label="Deschide locul în OpenStreetMap (filă nouă)">
          Deschide în OpenStreetMap <ExternalIcon size={16} />
        </a>
      </p>
    </section>
  )
}

// Presentational detail view; `status` is one of loading | error | not-found | success.
export default function EventDetail({ status, event, error, onRetry }) {
  if (status === 'loading') return <LoadingScreen />
  if (status === 'not-found') return (
    <div className="empty-state" role="alert">
      <p className="empty-state__label">Eroare 404</p>
      <h1 className="empty-state__title">Evenimentul nu a fost găsit.</h1>
      <p className="empty-state__text">Este posibil ca evenimentul să fi fost șters sau linkul să fie greșit.</p>
      <Link className="btn btn--primary" to="/#evenimente">Vezi toate evenimentele</Link>
    </div>
  )
  if (status === 'error') return (
    <div className="empty-state" role="alert">
      <p className="empty-state__label">Conexiune întreruptă</p>
      <h1 className="empty-state__title">Nu am putut încărca evenimentul.</h1>
      <p className="empty-state__text">{error}</p>
      <div className="detail-actions">
        <button type="button" className="btn btn--primary" onClick={onRetry}>Încearcă din nou</button>
        <BackLink />
      </div>
    </div>
  )

  const dateLabel = formatEventDateRange(event.startAt, event.endAt)
  return (
    <article className="event-detail">
      <BackLink />
      <div className="event-detail__media">
        <EventImage url={event.imageUrlLarge} fallbackUrl={event.imageUrl} className="event-detail-media" eager />
        {startsToday(event.startAt) && <span className="badge-today">Azi</span>}
      </div>
      {/* On a wide screen the body sits beside the photo, so the ticket button is on the first screen. */}
      <div className="event-detail__body">
        <div className="event-detail__head">
          <p className="event-detail__source">{event.sourceName || 'Cluj-Napoca'}</p>
          <h1 className="event-detail__title">{event.title}</h1>
        </div>
        <dl className="event-details detail-facts">
          <div><dt>Data</dt><dd>{dateLabel ? <time dateTime={event.startAt}>{dateLabel}</time> : 'Data va fi anunțată'}</dd></div>
          <div>
            <dt>Locație</dt>
            <dd>{event.venueName}{event.venueAddress && <span className="detail-address">{event.venueAddress}</span>}</dd>
          </div>
          <div><dt>Preț</dt><dd>{event.price}</dd></div>
          {event.sourceName && <div><dt>Sursă</dt><dd>{event.sourceName}</dd></div>}
        </dl>
        {/* The source link stays above the description so it is visible without scrolling; on a phone it
            stays at the foot of the screen, under the thumb (Fitts). */}
        <div className="detail-actions detail-actions--ticket">
          {event.sourceUrl ? (
            <div className="ticket-cta">
              <a className="btn btn--primary btn--lg btn--ticket" href={event.sourceUrl} target="_blank" rel="noopener noreferrer"
                aria-label={`${TICKET_LABEL}: se deschide ${sourceSite(event)} (filă nouă)`}>
                <span>{TICKET_LABEL}</span> <ExternalIcon />
              </a>
              <p className="ticket-cta__note">Se deschide pe {sourceSite(event)}, într-o filă nouă.</p>
            </div>
          ) : <p className="source-unavailable">Sursa originală nu este disponibilă.</p>}
        </div>
        <EventLocation event={event} />
        {event.description && <p className="event-description">{event.description}</p>}
      </div>
    </article>
  )
}
