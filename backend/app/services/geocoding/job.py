"""Geocode upcoming events that have no coordinates, using the persistent cache."""

import logging
from dataclasses import dataclass

import httpx
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import Event
from app.services.geocoding import cache
from app.services.geocoding.keys import venue_key
from app.services.geocoding.manual_venues import seed_manual_venues
from app.services.geocoding.nominatim import NominatimClient

logger = logging.getLogger(__name__)

_UPCOMING = func.coalesce(Event.end_at, Event.start_at) >= func.now()


@dataclass
class GeocodingReport:
    keys_total: int = 0
    cache_hits: int = 0
    geocoded: int = 0
    not_found: int = 0
    errors: int = 0
    skipped_no_key: int = 0
    events_updated: int = 0
    requests_made: int = 0
    upcoming_total: int = 0
    upcoming_with_coords: int = 0

    @property
    def coverage(self) -> float:
        return self.upcoming_with_coords / self.upcoming_total if self.upcoming_total else 0.0


def _apply(db: Session, event_ids: list[int], coords: tuple[float, float]) -> int:
    """Set coordinates on events that still lack them; source-provided ones are kept."""
    result = db.execute(
        update(Event)
        .where(Event.id.in_(event_ids), or_(Event.lat.is_(None), Event.lng.is_(None)))
        .values(lat=coords[0], lng=coords[1])
    )
    return result.rowcount


def _coverage_counts(db: Session) -> tuple[int, int]:
    total, with_coords = db.execute(
        select(
            func.count(),
            func.count().filter(Event.lat.is_not(None), Event.lng.is_not(None)),
        ).where(_UPCOMING)
    ).one()
    return total, with_coords


def run_geocoding(
    db: Session,
    client: NominatimClient,
    *,
    limit: int | None = None,
    dry_run: bool = False,
) -> GeocodingReport:
    report = GeocodingReport()
    if not dry_run:
        seed_manual_venues(db)

    rows = db.execute(
        select(Event.id, Event.venue_name, Event.venue_address, Event.venue_city).where(
            _UPCOMING, or_(Event.lat.is_(None), Event.lng.is_(None))
        )
    ).all()
    ids_by_key: dict[str, list[int]] = {}
    sample: dict[str, tuple] = {}
    for event_id, name, address, city in rows:
        key = venue_key(name, address, city)
        if key is None:
            report.skipped_no_key += 1
            continue
        ids_by_key.setdefault(key, []).append(event_id)
        sample.setdefault(key, (name, address, city))
    report.keys_total = len(ids_by_key)

    cached = cache.lookup(db, ids_by_key)
    missing: list[str] = []
    for key, ids in ids_by_key.items():
        if key not in cached:
            missing.append(key)
        elif cached[key] is not None:
            report.cache_hits += 1
            if not dry_run:
                report.events_updated += _apply(db, ids, cached[key])
    if not dry_run:
        db.commit()

    if limit is not None:
        missing = missing[:limit]
    if dry_run:
        logger.info("Dry run: %d venue keys would be geocoded", len(missing))
    else:
        requests_before = client.requests_made
        for key in missing:
            name, address, city = sample[key]
            try:
                result = client.geocode_venue(name, address, city)
            except httpx.HTTPError as exc:
                logger.warning("Geocoding failed for %r: %s", key, exc)
                report.errors += 1
                continue
            cache.store(db, key, result)
            if result is None:
                report.not_found += 1
            else:
                report.geocoded += 1
                report.events_updated += _apply(db, ids_by_key[key], (result.lat, result.lng))
            db.commit()
        report.requests_made = client.requests_made - requests_before

    report.upcoming_total, report.upcoming_with_coords = _coverage_counts(db)
    return report


def run_geocoding_job(*, limit: int | None = None, dry_run: bool = False) -> GeocodingReport:
    """Run the job with its own DB session and Nominatim client, and log the report."""
    with SessionLocal() as db, NominatimClient() as client:
        report = run_geocoding(db, client, limit=limit, dry_run=dry_run)
    logger.info(
        "Geocoding done: keys=%d cache_hits=%d geocoded=%d not_found=%d errors=%d "
        "events_updated=%d requests=%d coverage=%d/%d (%.1f%%)",
        report.keys_total,
        report.cache_hits,
        report.geocoded,
        report.not_found,
        report.errors,
        report.events_updated,
        report.requests_made,
        report.upcoming_with_coords,
        report.upcoming_total,
        report.coverage * 100,
    )
    return report
