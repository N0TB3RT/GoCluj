"""Persistent geocoding cache backed by the venue_geocodes table."""

from collections.abc import Collection

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models.venue_geocode import VenueGeocode
from app.services.geocoding.nominatim import GeocodeResult

_COLUMNS = ("lat", "lng", "source", "query", "display_name")


def lookup(db: Session, keys: Collection[str]) -> dict[str, tuple[float, float] | None]:
    """Return cached entries for the given keys; None marks a cached "not found"."""
    if not keys:
        return {}
    rows = db.execute(
        select(VenueGeocode.key, VenueGeocode.lat, VenueGeocode.lng).where(
            VenueGeocode.key.in_(list(keys))
        )
    )
    return {
        key: (lat, lng) if lat is not None and lng is not None else None
        for key, lat, lng in rows
    }


def store(db: Session, key: str, result: GeocodeResult | None) -> None:
    """Upsert a Nominatim result (or a negative entry); never overwrites a manual row."""
    values = {
        "key": key,
        "lat": result.lat if result else None,
        "lng": result.lng if result else None,
        "source": "nominatim",
        "query": result.query if result else None,
        "display_name": result.display_name if result else None,
    }
    stmt = insert(VenueGeocode).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["key"],
        set_={
            **{col: stmt.excluded[col] for col in _COLUMNS},
            "updated_at": func.now(),
        },
        where=VenueGeocode.source != "manual",
    )
    db.execute(stmt)
