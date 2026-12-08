import { useEffect, useLayoutEffect } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import EventDetail from './components/EventDetail.jsx'
import SiteFooter from './components/SiteFooter.jsx'
import SiteHeader from './components/SiteHeader.jsx'
import useEvent from './hooks/useEvent.js'

function EventDetailContent({ id, initialEvent }) {
  const { status, event, error, reload } = useEvent(id, initialEvent)
  const title = event?.title

  // A new page starts at its top (also inside the card-to-page View Transition, before the snapshot).
  useLayoutEffect(() => { window.scrollTo(0, 0) }, [id])

  useEffect(() => {
    if (!title) return undefined
    const previous = document.title
    document.title = `${title} · GoCluj`
    return () => { document.title = previous }
  }, [title])

  return (
    <>
      <SiteHeader skipTo="#continut" />
      <main id="continut" tabIndex={-1} className="detail-shell">
        <div className="wrap">
          <EventDetail status={status} event={event} error={error} onRetry={reload} />
        </div>
      </main>
      <SiteFooter />
    </>
  )
}

export default function EventDetailPage() {
  const { id } = useParams()
  const { state } = useLocation()
  return <EventDetailContent key={id} id={id} initialEvent={state?.event ?? null} />
}
