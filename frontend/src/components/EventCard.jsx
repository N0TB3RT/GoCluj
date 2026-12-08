import { Link, useNavigate } from 'react-router-dom'
import { isPlainClick, navigateWithTransition } from '../motion.js'
import { formatEventDateRange, startsToday } from '../utils/eventDate.js'
import EventImage from './EventImage.jsx'
import { ArrowIcon, ExternalIcon } from './Icons.jsx'

export default function EventCard({ event, index = 0, isNew = false }) {
  const navigate = useNavigate()
  const dateLabel = formatEventDateRange(event.startAt, event.endAt)
  const today = startsToday(event.startAt)
  const detailHref = event.id == null ? null : `/evenimente/${encodeURIComponent(event.id)}`

  // Origin awareness and Doherty: the clicked card's picture and title travel to the detail page,
  // which opens at once from the card's own data (router state) while the API call catches up.
  function openDetail(clickEvent) {
    if (!isPlainClick(clickEvent)) return
    clickEvent.preventDefault()
    const card = clickEvent.currentTarget.closest('.event-card')
    card?.querySelector('.event-media')?.style.setProperty('view-transition-name', 'event-media')
    card?.querySelector('.event-card__title')?.style.setProperty('view-transition-name', 'event-title')
    navigateWithTransition(navigate, detailHref, { state: { event } })
  }

  return (
    <article
      className={`card event-card${today ? ' is-today' : ''}${isNew ? ' is-new' : ''}`}
      style={isNew ? { '--i': index } : undefined}
    >
      <EventImage url={event.imageUrl} />
      {today && <span className="badge-today">Azi</span>}
      <div className="event-card-body">
        <p className="event-card__source">{event.sourceName || 'Cluj-Napoca'}</p>
        <h3 className="event-card__title">
          {detailHref == null ? event.title : (
            <Link className="event-title-link" to={detailHref} state={{ event }} onClick={openDetail}>{event.title}</Link>
          )}
        </h3>
        <dl className="event-details">
          <div><dt>Data</dt><dd>{dateLabel ? <time dateTime={event.startAt}>{dateLabel}</time> : 'Data va fi anunțată'}</dd></div>
          <div><dt>Locație</dt><dd>{event.venueName}</dd></div>
          <div><dt>Preț</dt><dd>{event.price}</dd></div>
        </dl>
        {/* Two ways on, two weights: the card itself opens the GoCluj page (the "Detalii" cue only shows
            that, the title is the link), and a small outlined button goes straight to the tickets. */}
        <div className="event-card__foot">
          {detailHref != null && <span className="event-card__more" aria-hidden="true">Detalii <ArrowIcon /></span>}
          {event.sourceUrl ? (
            <a className="btn btn--secondary btn--sm event-ticket" href={event.sourceUrl} target="_blank" rel="noopener noreferrer"
              aria-label={`${event.isFree ? 'Vezi pe sursă' : 'Bilete'}: ${event.title}${event.sourceName ? `, pe ${event.sourceName}` : ''} (filă nouă)`}>
              <span>{event.isFree ? 'Sursa' : 'Bilete'}</span>
              <ExternalIcon size={16} />
            </a>
          ) : <p className="source-unavailable">Sursa originală nu este disponibilă.</p>}
        </div>
      </div>
    </article>
  )
}
