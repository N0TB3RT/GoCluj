import L from 'leaflet'
import { useEffect, useMemo, useRef } from 'react'
import { AttributionControl, MapContainer, Marker, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet'
import MarkerClusterGroup from 'react-leaflet-cluster'
import 'react-leaflet-cluster/dist/assets/MarkerCluster.css'
import { Link } from 'react-router-dom'
import { formatEventDateRange } from '../utils/eventDate.js'
import { CLUJ_CENTER, OSM_ATTRIBUTION, OSM_TILES, pinIcon } from './mapShared.js'

function clusterIcon(cluster) {
  const count = cluster.getChildCount()
  const size = count < 10 ? 38 : count < 50 ? 46 : 54
  return L.divIcon({
    className: 'map-cluster',
    // the count is the button's name: "12 evenimente aici"
    html: `<span>${count}<span class="sr-only"> ${count === 1 ? 'eveniment' : 'evenimente'} aici</span></span>`,
    iconSize: L.point(size, size),
  })
}

// The visible area as the API's bbox (min_lng,min_lat,max_lng,max_lat), rounded outwards to 4 decimals
// (about 10 m) so a pin on the edge is never cut off and tiny moves do not ask again.
function toBbox(bounds) {
  const down = (value, limit) => Math.max(-limit, Math.floor(value * 1e4) / 1e4)
  const up = (value, limit) => Math.min(limit, Math.ceil(value * 1e4) / 1e4)
  return [
    down(bounds.getWest(), 180), down(bounds.getSouth(), 90),
    up(bounds.getEast(), 180), up(bounds.getNorth(), 90),
  ].join(',')
}

// Reports the area once the map is laid out, then after every move or zoom (once it settles).
function BoundsWatcher({ onChange }) {
  const map = useMap()
  const timer = useRef(null)
  const report = useRef(onChange)
  useEffect(() => { report.current = onChange }, [onChange])
  const schedule = () => {
    clearTimeout(timer.current)
    timer.current = setTimeout(() => report.current(toBbox(map.getBounds())), 250)
  }
  useMapEvents({ moveend: schedule, zoomend: schedule, resize: schedule })
  useEffect(() => {
    report.current(toBbox(map.getBounds()))
    return () => clearTimeout(timer.current)
  }, [map])
  return null
}

function EventPopup({ event }) {
  return (
    <div className="map-popup">
      <p className="map-popup__date">{formatEventDateRange(event.startAt, event.endAt)}</p>
      <p className="map-popup__title">{event.title}</p>
      <p className="map-popup__venue">{event.venueName}</p>
      {event.id != null && (
        <Link className="map-popup__link" to={`/evenimente/${event.id}`} state={{ event }}>
          Vezi detalii <span aria-hidden="true">→</span>
        </Link>
      )}
    </div>
  )
}

// `embedded`: the map sits inside a longer page, so the wheel scrolls the page (zoom with the
// buttons) and on a phone one finger scrolls past it too.
export default function EventsMap({ events, onBoundsChange, embedded = false }) {
  const located = useMemo(() => events.filter((event) => event.lat !== null && event.lng !== null), [events])
  const touch = embedded && L.Browser.mobile
  return (
    <MapContainer
      className="gc-map events-map" center={CLUJ_CENTER} zoom={13} minZoom={4} maxZoom={19} attributionControl={false}
      scrollWheelZoom={!embedded} dragging={!touch} touchZoom={!touch}
    >
      <TileLayer url={OSM_TILES} attribution={OSM_ATTRIBUTION} maxZoom={19} />
      <AttributionControl prefix={false} />
      <BoundsWatcher onChange={onBoundsChange} />
      <MarkerClusterGroup chunkedLoading iconCreateFunction={clusterIcon} showCoverageOnHover={false} maxClusterRadius={48}>
        {located.map((event) => (
          <Marker key={event.key} position={[event.lat, event.lng]} icon={pinIcon} title={event.title} alt={event.title}>
            <Popup><EventPopup event={event} /></Popup>
          </Marker>
        ))}
      </MarkerClusterGroup>
    </MapContainer>
  )
}
