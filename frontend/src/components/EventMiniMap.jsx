import L from 'leaflet'
import { AttributionControl, MapContainer, Marker, TileLayer } from 'react-leaflet'
import { OSM_ATTRIBUTION, OSM_TILES, pinIcon } from './mapShared.js'

// FE-03: where the event is, on the detail page. The page scrolls over it: the wheel never zooms it,
// and on a phone one finger scrolls the page instead of dragging the map (the +/− buttons zoom).
export default function EventMiniMap({ lat, lng, title }) {
  return (
    <MapContainer className="gc-map mini-map" center={[lat, lng]} zoom={16} maxZoom={19}
      scrollWheelZoom={false} dragging={!L.Browser.mobile} touchZoom={!L.Browser.mobile} attributionControl={false}>
      <TileLayer url={OSM_TILES} attribution={OSM_ATTRIBUTION} maxZoom={19} />
      <AttributionControl prefix={false} />
      <Marker position={[lat, lng]} icon={pinIcon} title={title} alt={title} keyboard={false} />
    </MapContainer>
  )
}
