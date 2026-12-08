"""Hand-verified venue coordinates that always win over Nominatim."""

from dataclasses import dataclass

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.venue_geocode import VenueGeocode
from app.services.geocoding.keys import venue_key


@dataclass(frozen=True)
class ManualVenue:
    name: str
    lat: float
    lng: float
    aliases: tuple[str, ...] = ()


# To add a venue, append an entry with a comment naming the coordinate source.
# Aliases only need to differ in wording: matching ignores case, diacritics and punctuation.
# Sources: "Nominatim lookup 2026-12-07" = search by exact venue name (OSM element id given);
# "LiveTickets" = coordinates published by the LiveTickets source for the same venue.
MANUAL_VENUES: tuple[ManualVenue, ...] = (
    # Nominatim lookup 2026-12-07: OSM way 210654887 (BTarena, Aleea Stadionului 4).
    ManualVenue(
        "BT Arena",
        46.76715,
        23.57043,
        aliases=(
            "BTarena",
            "Sala Polivalenta BTarena",
            "Sala Polivalenta",
            "Sala Polivalenta Cluj-Napoca",
        ),
    ),
    # Nominatim lookup 2026-12-07: OSM way 169044366 (stadium).
    ManualVenue("Cluj Arena", 46.76858, 23.57245, aliases=("Stadionul Cluj Arena",)),
    # Nominatim lookup 2026-12-07: OSM way 202370085. The opera and the "Lucian Blaga"
    # National Theatre share one building (Piata Stefan cel Mare), hence one entry.
    ManualVenue(
        "Opera Nationala Romana Cluj-Napoca",
        46.77013,
        23.59749,
        aliases=(
            "Opera Nationala Romana",
            "Opera Nationala Cluj",
            "Teatrul National Lucian Blaga",
            "Teatrul National Lucian Blaga Cluj-Napoca",
            "Teatrul National Cluj-Napoca",
        ),
    ),
    # Nominatim lookup 2026-12-07: OSM way 108068969 (Piata Lucian Blaga 1-3).
    ManualVenue(
        "Casa de Cultura a Studentilor Cluj-Napoca",
        46.76675,
        23.58632,
        aliases=("Casa de Cultura a Studentilor", "Casa de Cultura a Studentilor Dumitru Farcas"),
    ),
    # Nominatim lookup 2026-12-07: OSM node 13039699403 (the street query lands 300 m away).
    ManualVenue("MINA Museum Cluj-Napoca", 46.77953, 23.65694, aliases=("MINA Museum",)),
    # Nominatim lookup 2026-12-07: OSM node 2333042157 ("Irish & Music Pub", Strada Horea 5).
    ManualVenue("Irish Music Pub", 46.77501, 23.58703),
    # Nominatim lookup 2026-12-07: OSM nodes at Strada Republicii 110 (Zorilor); the plain
    # street query returns Republicii in the city centre, 1.2 km away.
    ManualVenue("Machines Venue", 46.75704, 23.59369),
    # LiveTickets source coordinates for Plan B, Strada Piezisa. OSM only has an unrelated gallery.
    ManualVenue("Plan B", 46.76386, 23.57675),
    # Approximate (street corner, no OSM POI): the Strada Paris way 44194781 and the Strada
    # Ploiesti way 31622095 have Nominatim points within ~15 m of each other here.
    ManualVenue("Edison House of Music", 46.77760, 23.59790),
    # Nominatim lookup 2026-12-07: OSM building way 276966712, Strada Petofi Sandor 4.
    ManualVenue("Pasta Nostra", 46.77390, 23.60624),
    # Nominatim lookup 2026-12-07: OSM way 202294660 (Palatul Josika, Piata Unirii 10).
    ManualVenue("Planetarium Cafe", 46.76871, 23.58899),
    # Nominatim lookup 2026-12-07: OSM way 217980306 and node 13352668039 (Str. I. C. Bratianu 25),
    # the same building. Some events list "Str. Bucium Nr. 2", which Nominatim resolves to the
    # Bucium street in Manastur, 2 km away.
    ManualVenue(
        "Academia Nationala de Muzica Gheorghe Dima",
        46.76869,
        23.59279,
        aliases=(
            "Academia de Muzica Gheorghe Dima",
            "Sala Studio - Academia Nationala de Muzica Gheorghe Dima",
            "Sala Heritage, ANMGD",
        ),
    ),
    # Nominatim lookup 2026-12-07: OSM way 43276243.
    ManualVenue(
        "Parcul Etnografic National Romulus Vuia",
        46.77866,
        23.55505,
        aliases=("Parcul Etnografic Romulus Vuia",),
    ),
    # Nominatim lookup 2026-12-07: OSM node 310644665 (Piata Mihai Viteazu 11).
    ManualVenue(
        "Cinema Florin Piersic",
        46.77476,
        23.59020,
        aliases=("Cinema Teatru Florin Piersic",),
    ),
    # Nominatim lookup 2026-12-07: OSM node 4448498110 (Aleea Stadionului 2).
    ManualVenue("Form Space", 46.76765, 23.57288),
    # Nominatim lookup 2026-12-07: OSM node 4197072228 (Strada Bucegi 11A).
    ManualVenue("Cinema Dacia", 46.75439, 23.55676),
    # Nominatim lookup 2026-12-07: OSM way 224493491 (the address query lands on a bank 200 m away).
    ManualVenue("Hotel Univers T", 46.77250, 23.62697, aliases=("Hotel Univers",)),
    # Nominatim lookup 2026-12-07: OSM way 167188765 (Strada Aurel Vlaicu 3); the address query
    # returns a bank in the same building row.
    ManualVenue("Cinema Marasti", 46.77947, 23.61742),
    # Nominatim lookup 2026-12-07: OSM node 962177331 (Strada Georges Clemenceau 1).
    ManualVenue("Klausen Pubhouse Cluj", 46.77101, 23.58700, aliases=("Klausen Pubhouse",)),
    # Nominatim lookup 2026-12-07: OSM node 3076743433 (Piata Muzeului 3).
    ManualVenue("Bardot", 46.77156, 23.58712),
    # Nominatim lookup 2026-12-07: OSM node 1710557032 (Club NOA, Strada Republicii 109).
    ManualVenue("Club NOA", 46.75678, 23.59458, aliases=("NOA Club",)),
    # Nominatim lookup 2026-12-07: OSM node 736625363 (After 8, Strada Brassai Samuel 12).
    ManualVenue("After Eight", 46.77263, 23.59321, aliases=("After 8",)),
    # LiveTickets source coordinates (Calea Manastur 6).
    ManualVenue("Euphoria Music Hall", 46.76304, 23.57134),
    # Nominatim lookup 2026-12-07: OSM node 2304875280 (Calea Turzii 160).
    ManualVenue("Restaurant Rod", 46.75113, 23.59400, aliases=("Terasa Restaurant ROD",)),
)


def seed_manual_venues(db: Session) -> int:
    """Upsert one cache row per venue name and alias; manual rows always overwrite."""
    rows: dict[str, dict] = {}
    for venue in MANUAL_VENUES:
        for label in (venue.name, *venue.aliases):
            key = venue_key(label, None, None)
            if key is None:
                continue
            rows[key] = {
                "key": key,
                "lat": venue.lat,
                "lng": venue.lng,
                "source": "manual",
                "query": label,
                "display_name": venue.name,
            }
    if not rows:
        return 0
    stmt = insert(VenueGeocode).values(list(rows.values()))
    stmt = stmt.on_conflict_do_update(
        index_elements=["key"],
        set_={
            col: stmt.excluded[col]
            for col in ("lat", "lng", "source", "query", "display_name")
        }
        | {"updated_at": func.now()},
    )
    db.execute(stmt)
    db.commit()
    return len(rows)
