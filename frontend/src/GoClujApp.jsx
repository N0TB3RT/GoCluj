import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import EventFilters from './components/EventFilters.jsx'
import EventsMapPanel from './components/EventsMapPanel.jsx'
import EventsList from './components/EventsList.jsx'
import { ArrowIcon, PinIcon } from './components/Icons.jsx'
import RefreshButton from './components/RefreshButton.jsx'
import SiteFooter from './components/SiteFooter.jsx'
import SiteHeader from './components/SiteHeader.jsx'
import useEvents from './hooks/useEvents.js'
import useFeedFilters from './hooks/useFeedFilters.js'
import { formatEventCount } from './utils/eventDate.js'

/*
  The page is a tool first: a photo banner of Cluj with the title, then straight into the list, with
  its search and filters on top (the category chips appear once /api/categories answers). Then the same
  events on a map of Cluj, and the footer. Palette and buttons: theme.css and site.css.
*/
function GoClujApp() {
  const { filters, apiFilters, categories, updateFilters, clearFilters, filtered, search } = useFeedFilters()
  const { status, events, total, error, reload, hasMore, loadMore, loadingMore, loadMoreError, firstNew, pending } = useEvents(apiFilters)
  const loading = status === 'loading'
  const { hash } = useLocation()

  // Arriving from another route (e.g. the detail page) does not scroll to the hash by itself. "#top" is
  // the top of the document (as in the HTML spec), so it needs no element of its own.
  useEffect(() => {
    if (hash === '#top') window.scrollTo(0, 0)
    else if (hash) document.getElementById(hash.slice(1))?.scrollIntoView()
  }, [hash])

  const counted = status === 'success' && !pending
  let countText = ''
  if (counted) countText = filtered ? `${formatEventCount(total)} ${total === 1 ? 'găsit' : 'găsite'}` : `${formatEventCount(total)} în listă`
  else if (pending) countText = 'Se caută…'

  return (
    <>
      <SiteHeader skipTo="#evenimente" />
      <main>
        <section className="hero hero--photo" data-enter aria-labelledby="hero-titlu">
          <img
            className="hero__bg"
            src="/images/cluj-sunset.jpg"
            alt="Clujul la apus, văzut de pe un deal: blocurile orașului și dealurile din spate"
            fetchPriority="high"
            width="1920"
            height="1275"
          />
          <div className="wrap hero__wrap">
            <div className="hero__box">
              <p className="hero__notice enter-item" style={{ '--i': 0 }}>
                {counted && !filtered
                  ? <><span key={total} className="count-pop">{formatEventCount(total)}</span> de pe iaBilet și LiveTickets</>
                  : 'Evenimente de pe iaBilet și LiveTickets'}
              </p>
              <h1 id="hero-titlu" className="hero__title">
                <span className="line"><span style={{ '--i': 0 }}>Evenimente</span></span>
                {/* follow-through: the red full stop lands a beat after the line has stopped */}
                <span className="line"><span style={{ '--i': 1 }}>în Cluj<span className="hero__dot" aria-hidden="true" /></span></span>
              </h1>
              <p className="hero__lead enter-item" style={{ '--i': 2 }}>
                Concertele, spectacolele și expozițiile din <span className="nowrap">Cluj-Napoca</span>, ordonate după dată.
                Biletul îl iei de pe <span className="nowrap">site-ul sursei</span>.
              </p>
            </div>
          </div>
        </section>

        <section id="evenimente" tabIndex={-1} aria-labelledby="events-heading" className="section section--events">
          <div className="wrap">
            <div className="events-head">
              <h2 id="events-heading" className="section__title events-head__title">Toate evenimentele, după dată</h2>
              <div className="events-meta">
                <p className="events-count" aria-live="polite">{countText}</p>
                <Link className="text-btn btn--map" to={`/harta${search}`}>
                  <PinIcon /> <span>Vezi pe hartă</span>
                </Link>
                <RefreshButton onRefresh={reload} loading={loading} />
              </div>
            </div>
            <EventFilters categories={categories} filters={filters} onChange={updateFilters} onClear={clearFilters} />
            <EventsList status={status} events={events} error={error} onRetry={reload} firstNew={firstNew}
              hasMore={hasMore} loadingMore={loadingMore} loadMoreError={loadMoreError} onLoadMore={loadMore}
              pending={pending} filtered={filtered} onClearFilters={clearFilters} />
          </div>
        </section>

        {/* The list's events on the map, with the list's filters; /harta is the same map full size. */}
        <section id="harta" tabIndex={-1} aria-labelledby="map-heading" className="section section--map">
          <div className="wrap">
            <EventsMapPanel
              apiFilters={apiFilters}
              filtered={filtered}
              onClearFilters={clearFilters}
              listHref="#evenimente"
              title="Evenimentele pe hartă"
              titleId="map-heading"
              embedded
              action={(
                <Link className="text-btn btn--map" to={`/harta${search}`}>
                  <span>Deschide harta mare</span> <ArrowIcon />
                </Link>
              )}
            />
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  )
}

export default GoClujApp
