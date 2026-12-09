// What the map page and the detail page's mini-map share: the tiles, Cluj's centre and the pin.
// Leaflet reads `window` when it loads, so only lazily loaded components import this module.
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'

// Piața Unirii: the centre of Cluj-Napoca.
export const CLUJ_CENTER = [46.7697, 23.5897]
export const OSM_TILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
export const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'

// One pin for every event: a drawn marker (Leaflet's default image does not survive bundling).
export const pinIcon = L.divIcon({
  className: 'map-pin',
  html: '<span class="map-pin__body"></span>',
  // a 24px drop turned 45°: its tip sits 33px down, in the middle
  iconSize: [30, 36],
  iconAnchor: [15, 33],
  popupAnchor: [0, -30],
})
