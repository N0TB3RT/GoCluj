from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select

from app.models import Event
from app.models.venue_geocode import VenueGeocode
from app.schemas.ingest import EventIngest
from app.services.geocoding import cache
from app.services.geocoding.job import run_geocoding
from app.services.geocoding.keys import venue_key
from app.services.geocoding.manual_venues import MANUAL_VENUES, seed_manual_venues
from app.services.geocoding.nominatim import GeocodeResult
from app.services.ingest import upsert_events
from tests.test_ingest import make_event


class FakeClient:
    def __init__(self, results=None, error=None):
        self.results = results or {}
        self.error = error
        self.requests_made = 0
        self.calls = []

    def geocode_venue(self, name, address, city="Cluj-Napoca"):
        self.requests_made += 1
        self.calls.append(name)
        if self.error:
            raise self.error
        coords = self.results.get(name)
        if coords is None:
            return None
        return GeocodeResult(lat=coords[0], lng=coords[1], display_name=name, query=name)


def add_event(db, ext, venue="Some Hall", days=5, lat=None, lng=None):
    start = datetime.now(UTC) + timedelta(days=days)
    db.add(
        Event(
            source_name="T",
            external_id=ext,
            source_url=f"https://x/{ext}",
            title="t",
            start_at=start,
            venue_name=venue,
            venue_city="Cluj-Napoca",
            lat=lat,
            lng=lng,
        )
    )
    db.commit()


def coords(db, ext):
    event = db.scalars(select(Event).where(Event.external_id == ext)).one()
    db.refresh(event)
    return event.lat, event.lng


def test_miss_is_geocoded_stored_and_applied(db_session):
    add_event(db_session, "a", "Hall A")
    add_event(db_session, "b", "Hall A")
    client = FakeClient({"Hall A": (46.77, 23.59)})
    report = run_geocoding(db_session, client)
    assert (report.keys_total, report.geocoded, report.events_updated) == (1, 1, 2)
    assert client.requests_made == 1 == report.requests_made
    assert coords(db_session, "a") == (46.77, 23.59)
    assert cache.lookup(db_session, [venue_key("Hall A", None, "Cluj-Napoca")]) == {
        venue_key("Hall A", None, "Cluj-Napoca"): (46.77, 23.59)
    }


def test_second_run_makes_no_requests(db_session):
    add_event(db_session, "a", "Hall A")
    add_event(db_session, "b", "Nowhere")
    client = FakeClient({"Hall A": (46.77, 23.59)})
    run_geocoding(db_session, client)
    client2 = FakeClient()
    report = run_geocoding(db_session, client2)
    assert client2.requests_made == 0
    assert report.geocoded == 0 and report.not_found == 0


def test_negative_result_cached_as_null(db_session):
    add_event(db_session, "a", "Nowhere")
    report = run_geocoding(db_session, FakeClient())
    assert report.not_found == 1
    row = db_session.get(VenueGeocode, venue_key("Nowhere", None, "Cluj-Napoca"))
    assert row.lat is None and row.lng is None and row.source == "nominatim"
    assert coords(db_session, "a") == (None, None)


def test_manual_venue_wins_and_is_not_overwritten(db_session):
    manual = MANUAL_VENUES[0]
    add_event(db_session, "a", manual.name)
    client = FakeClient({manual.name: (1.0, 1.0)})
    report = run_geocoding(db_session, client)
    assert client.requests_made == 0
    assert report.cache_hits == 1
    assert coords(db_session, "a") == (manual.lat, manual.lng)

    key = venue_key(manual.name, None, None)
    cache.store(db_session, key, GeocodeResult(1.0, 1.0, None, "q"))
    db_session.commit()
    row = db_session.get(VenueGeocode, key)
    db_session.refresh(row)
    assert (row.lat, row.lng, row.source) == (manual.lat, manual.lng, "manual")


def test_seed_overwrites_nominatim_row_and_covers_aliases(db_session):
    manual = next(v for v in MANUAL_VENUES if v.aliases)
    key = venue_key(manual.aliases[0], None, None)
    cache.store(db_session, key, GeocodeResult(1.0, 1.0, None, "q"))
    db_session.commit()
    seed_manual_venues(db_session)
    row = db_session.get(VenueGeocode, key)
    db_session.refresh(row)
    assert (row.lat, row.lng, row.source) == (manual.lat, manual.lng, "manual")


def test_source_coordinates_preserved(db_session):
    add_event(db_session, "a", "Hall A", lat=45.0, lng=22.0)
    add_event(db_session, "b", "Hall A")
    run_geocoding(db_session, FakeClient({"Hall A": (46.77, 23.59)}))
    assert coords(db_session, "a") == (45.0, 22.0)
    assert coords(db_session, "b") == (46.77, 23.59)


def test_past_events_ignored(db_session):
    add_event(db_session, "old", "Hall A", days=-5)
    client = FakeClient({"Hall A": (46.77, 23.59)})
    report = run_geocoding(db_session, client)
    assert client.requests_made == 0 and report.keys_total == 0
    assert coords(db_session, "old") == (None, None)


def test_limit_respected(db_session):
    for name in ("A", "B", "C"):
        add_event(db_session, name, f"Hall {name}")
    client = FakeClient({"Hall A": (46.7, 23.6), "Hall B": (46.7, 23.6), "Hall C": (46.7, 23.6)})
    report = run_geocoding(db_session, client, limit=2)
    assert client.requests_made == 2
    assert report.geocoded == 2 and report.keys_total == 3


def test_http_error_not_cached(db_session):
    add_event(db_session, "a", "Hall A")
    report = run_geocoding(db_session, FakeClient(error=httpx.ConnectError("boom")))
    assert report.errors == 1 and report.geocoded == 0
    assert cache.lookup(db_session, [venue_key("Hall A", None, "Cluj-Napoca")]) == {}


def test_event_without_venue_is_skipped(db_session):
    add_event(db_session, "a", None)
    report = run_geocoding(db_session, FakeClient())
    assert report.skipped_no_key == 1 and report.keys_total == 0


def test_coverage_numbers(db_session):
    add_event(db_session, "a", "Hall A")
    add_event(db_session, "b", "Nowhere")
    add_event(db_session, "c", "Hall C", lat=46.7, lng=23.6)
    add_event(db_session, "old", "Hall A", days=-5)
    report = run_geocoding(db_session, FakeClient({"Hall A": (46.77, 23.59)}))
    assert (report.upcoming_total, report.upcoming_with_coords) == (3, 2)
    assert abs(report.coverage - 2 / 3) < 1e-9


def test_coverage_with_no_events_is_zero(db_session):
    assert run_geocoding(db_session, FakeClient()).coverage == 0.0


def test_dry_run_writes_nothing(db_session):
    add_event(db_session, "a", "Hall A")
    client = FakeClient({"Hall A": (46.77, 23.59)})
    report = run_geocoding(db_session, client, dry_run=True)
    assert client.requests_made == 0 and report.events_updated == 0
    assert db_session.scalars(select(VenueGeocode)).all() == []
    assert coords(db_session, "a") == (None, None)


def _ingest(db, **venue):
    event = make_event("e1")
    event["venue"] = {"name": "Hall A", "address": None, "city": "Cluj-Napoca", **venue}
    upsert_events(db, [EventIngest.model_validate(event)])


def test_ingest_fills_coords_from_cache_and_keeps_them(db_session):
    key = venue_key("Hall A", None, "Cluj-Napoca")
    cache.store(db_session, key, GeocodeResult(46.77, 23.59, None, "q"))
    db_session.commit()
    _ingest(db_session, lat=None, lng=None)
    assert coords(db_session, "e1") == (46.77, 23.59)
    _ingest(db_session, lat=None, lng=None)
    assert coords(db_session, "e1") == (46.77, 23.59)


def test_ingest_source_coordinates_win_over_cache(db_session):
    key = venue_key("Hall A", None, "Cluj-Napoca")
    cache.store(db_session, key, GeocodeResult(46.77, 23.59, None, "q"))
    db_session.commit()
    _ingest(db_session, lat=46.1, lng=23.1)
    assert coords(db_session, "e1") == (46.1, 23.1)


def test_ingest_negative_cache_leaves_coords_null(db_session):
    cache.store(db_session, venue_key("Hall A", None, "Cluj-Napoca"), None)
    db_session.commit()
    _ingest(db_session, lat=None, lng=None)
    assert coords(db_session, "e1") == (None, None)


def test_manual_venues_are_in_cluj_and_keys_do_not_clash():
    from app.services.geocoding.nominatim import in_cluj

    owner: dict[str, str] = {}
    for venue in MANUAL_VENUES:
        assert in_cluj(venue.lat, venue.lng), venue.name
        for label in (venue.name, *venue.aliases):
            key = venue_key(label, None, None)
            assert owner.setdefault(key, venue.name) == venue.name, label
