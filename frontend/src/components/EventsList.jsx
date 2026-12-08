import EventCard from './EventCard.jsx'
import LoadingScreen from './LoadingScreen.jsx'

function SkeletonCards({ count = 3 }) {
  return Array.from({ length: count }, (_, i) => (
    <div key={i} className="card event-card event-card--skeleton" aria-hidden="true">
      <span className="skeleton skeleton--media" />
      <span className="skeleton skeleton--line" />
      <span className="skeleton skeleton--title" />
      <span className="skeleton skeleton--line skeleton--short" />
    </div>
  ))
}

// Staggering: the cards that just arrived (the first page, or the page "Încarcă mai multe" added,
// from index `firstNew` on) come in one after another; the ones already on screen stay still.
// `pending`: new filters' results are on their way; the current list stays, dimmed.
// `filtered`: the list answers search or filters, so an empty one gets its own message.
export default function EventsList({
  status, events, error, onRetry, hasMore = false, loadingMore = false, loadMoreError = null, onLoadMore,
  firstNew = 0, pending = false, filtered = false, onClearFilters,
}) {
  if (status === 'loading') return <LoadingScreen />
  if (status === 'error') return (
    <div className="empty-state" role="alert">
      <p className="empty-state__label">Conexiune întreruptă</p>
      <h3 className="empty-state__title">Nu am putut încărca evenimentele.</h3>
      <p className="empty-state__text">{error}</p>
      <button type="button" className="btn btn--primary" onClick={onRetry}>Încearcă din nou</button>
    </div>
  )
  if (events.length === 0 && filtered) return (
    <div className={`empty-state${pending ? ' is-pending' : ''}`} role="status">
      <p className="empty-state__label">Niciun rezultat</p>
      <h3 className="empty-state__title">Nu am găsit evenimente pentru filtrele alese.</h3>
      <p className="empty-state__text">Încearcă altă zi, altă categorie sau un cuvânt mai scurt.</p>
      <button type="button" className="btn btn--secondary" onClick={onClearFilters}>Șterge filtrele</button>
    </div>
  )
  if (events.length === 0) return (
    <div className="empty-state" role="status">
      <p className="empty-state__label">Lista e goală deocamdată</p>
      <h3 className="empty-state__title">Nu sunt evenimente disponibile momentan.</h3>
      <p className="empty-state__text">Evenimentele apar după ce rulează colectarea din surse. Revino în curând sau actualizează lista.</p>
      <button type="button" className="btn btn--primary" onClick={onRetry}>Actualizează lista</button>
    </div>
  )
  return (
    <>
      <div className={`event-grid${pending ? ' is-pending' : ''}`} aria-busy={pending || undefined}>
        {events.map((event, i) => (
          <EventCard key={event.key} event={event} isNew={i >= firstNew} index={i - firstNew} />
        ))}
        {loadingMore && <SkeletonCards />}
      </div>
      {(hasMore || loadMoreError) && (
        <div className="load-more">
          {loadMoreError && <p className="load-more-error" role="alert">{loadMoreError}</p>}
          {hasMore && (
            <button type="button" className="btn btn--secondary" onClick={onLoadMore} disabled={loadingMore} aria-busy={loadingMore}>
              {loadingMore ? 'Se încarcă…' : loadMoreError ? 'Încearcă din nou' : 'Încarcă mai multe'}
            </button>
          )}
        </div>
      )}
    </>
  )
}
