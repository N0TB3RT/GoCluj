"""Geocoding lookup cache keyed by a normalized venue key.

This is a cache of geocoding results, not a Venue entity: venues still live as
flat columns on ``events`` (a dedicated Venue entity is deferred). A row with
both ``lat`` and ``lng`` NULL means the venue was looked up and not found.
"""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class VenueGeocode(Base):
    __tablename__ = "venue_geocodes"
    __table_args__ = (
        CheckConstraint("source IN ('manual', 'nominatim')", name="ck_venue_geocodes_source"),
    )

    key: Mapped[str] = mapped_column(String(600), primary_key=True)
    lat: Mapped[float | None]
    lng: Mapped[float | None]
    source: Mapped[str] = mapped_column(String(20))
    query: Mapped[str | None] = mapped_column(Text)
    display_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
