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
    <section className="detail-section detail-location" aria-labelledby="detail-location-title">
      <h2 id="detail-location-title" className="detail-section__title">Pe hartă</h2>
      <div className="mini-map-frame" data-minimap="true">
        <Suspense fallback={<div className="mini-map mini-map--placeholder" aria-hidden="true" />}>
          <EventMiniMap lat={event.lat} lng={event.lng} title={event.venueName} />
        </Suspense>
        <p className="mini-map-frame__foot">
          <span className="mini-map-frame__venue">{event.venueName}</span>
          <a className="text-btn" href={osm} target="_blank" rel="noopener noreferrer" aria-label="Deschide locul în OpenStreetMap (filă nouă)">
            Deschide în OpenStreetMap <ExternalIcon size={16} />
          </a>
        </p>
      </div>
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
  /*
    Two rows on a wide screen. Above: the poster, and beside it what decides a visit (title, when,
    where) ending on the price and the ticket button, all on the first screen. Below: the description
    under the poster and the map beside it. On a phone everything stacks in that reading order and the
    price + ticket bar stays at the foot of the screen.
  */
  return (
    <article className="event-detail">
      <BackLink />
      <div className="event-detail__media">
        <EventImage url={event.imageUrlLarge} fallbackUrl={event.imageUrl} className="event-detail-media" eager />
        {startsToday(event.startAt) && <span className="badge-today">Azi</span>}
      </div>

      <div className="event-detail__summary">
        <div className="event-detail__head">
          <p className="event-detail__source">{event.sourceName ? `Din ${event.sourceName}` : 'Cluj-Napoca'}</p>
          <h1 className="event-detail__title">{event.title}</h1>
        </div>
        <dl className="detail-facts">
          <div>
            <dt>Când</dt>
            <dd>{dateLabel ? <time dateTime={event.startAt}>{dateLabel}</time> : 'Data va fi anunțată'}</dd>
          </div>
          <div>
            <dt>Unde</dt>
            <dd>{event.venueName}{event.venueAddress && <span className="detail-address">{event.venueAddress}</span>}</dd>
          </div>
        </dl>
        <div className="detail-actions detail-actions--ticket">
          <div className="ticket-cta">
            <p className="ticket-cta__price"><span>Preț</span> <strong>{event.price}</strong></p>
            {event.sourceUrl ? (
              <>
                <a className="btn btn--primary btn--lg btn--ticket" href={event.sourceUrl} target="_blank" rel="noopener noreferrer"
                  aria-label={`${TICKET_LABEL}: se deschide ${sourceSite(event)} (filă nouă)`}>
                  <span>{TICKET_LABEL}</span> <ExternalIcon />
                </a>
                <p className="ticket-cta__note">Se deschide pe {sourceSite(event)}, într-o filă nouă.</p>
              </>
            ) : <p className="source-unavailable">Sursa originală nu este disponibilă.</p>}
          </div>
        </div>
      </div>

      {event.description && (
        <section className="detail-section detail-about" aria-labelledby="detail-about-title">
          <h2 id="detail-about-title" className="detail-section__title">Despre eveniment</h2>
          <p className="event-description">{event.description}</p>
        </section>
      )}
      <EventLocation event={event} />
    </article>
  )
}
