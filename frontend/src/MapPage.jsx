import { useEffect, useLayoutEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'
import EventFilters from './components/EventFilters.jsx'
import EventsMapPanel from './components/EventsMapPanel.jsx'
import { ListIcon } from './components/Icons.jsx'
import SiteFooter from './components/SiteFooter.jsx'
import SiteHeader from './components/SiteHeader.jsx'
import useFeedFilters from './hooks/useFeedFilters.js'

/*
  FE-04: the list's events on a map of Cluj, on a page of its own. The filters are the list's own
  (same URL parameters, same component), so /harta?when=weekend shows on the map exactly the events
  /?when=weekend lists, the ones in the visible area.
*/
export default function MapPage() {
  const { filters, apiFilters, categories, updateFilters, clearFilters, filtered, search } = useFeedFilters()

  // The map opens at the top of the page, from any link: the header's, the footer's, the home page's,
  // and the header's again while already here (every navigation has a new key).
  const { key } = useLocation()
  useLayoutEffect(() => { window.scrollTo(0, 0) }, [key])

  useEffect(() => {
    const previous = document.title
    document.title = 'Harta evenimentelor · GoCluj'
    return () => { document.title = previous }
  }, [])

  return (
    <>
      <SiteHeader skipTo="#harta" />
      <main id="harta" tabIndex={-1} className="map-shell">
        <div className="wrap">
          <EventsMapPanel
            apiFilters={apiFilters}
            filtered={filtered}
            onClearFilters={clearFilters}
            listHref={`/${search}#evenimente`}
            title="Harta evenimentelor"
            titleAs="h1"
            action={(
              <Link className="text-btn btn--map" to={`/${search}#evenimente`}>
                <ListIcon /> <span>Vezi lista</span>
              </Link>
            )}
          >
            <EventFilters categories={categories} filters={filters} onChange={updateFilters} onClear={clearFilters} />
          </EventsMapPanel>
        </div>
      </main>
      <SiteFooter />
    </>
  )
}
