from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.schemas.category import CategoryName, CategorySlug


class VenueOut(BaseModel):
    """Venue information attached to a public event."""

    name: Annotated[str | None, Field(max_length=255)] = None
    address: Annotated[str | None, Field(max_length=255)] = None
    city: Annotated[str | None, Field(max_length=100)] = None
    lat: Annotated[float | None, Field(ge=-90, le=90)] = None
    lng: Annotated[float | None, Field(ge=-180, le=180)] = None


class EventOut(BaseModel):
    """Canonical public event representation."""

    model_config = ConfigDict(title="Event")

    id: int
    source_name: Annotated[str, Field(min_length=1, max_length=100)]
    source_url: Annotated[HttpUrl, Field(max_length=1000)]
    title: Annotated[str, Field(min_length=1, max_length=500)]
    description: str | None = None
    start_at: AwareDatetime
    end_at: AwareDatetime | None = None
    venue: VenueOut
    price_text: Annotated[str | None, Field(max_length=200)] = None
    is_free: bool | None = None
    categories: list[CategoryName]
    source_category: Annotated[str | None, Field(max_length=100)] = None
    image_url: Annotated[HttpUrl | None, Field(max_length=1000)] = None
    image_url_large: Annotated[HttpUrl | None, Field(max_length=1000)] = None

    @model_validator(mode="after")
    def end_not_before_start(self) -> "EventOut":
        if self.end_at is not None and self.end_at < self.start_at:
            raise ValueError("end_at must be on or after start_at")
        return self


class EventPage(BaseModel):
    """A page of events and the total matching result count."""

    items: list[EventOut]
    total: int
    limit: int
    offset: int


class EventFilters(BaseModel):
    """Query parameters accepted by GET /api/events; unknown parameters are rejected."""

    model_config = ConfigDict(extra="forbid")

    limit: Annotated[int, Field(ge=1, le=100)] = 20
    offset: Annotated[int, Field(ge=0)] = 0
    q: Annotated[
        str | None,
        Field(
            max_length=200,
            description=(
                "Optional case- and diacritic-insensitive search across titles, descriptions, "
                "and venue/location fields."
            ),
        ),
    ] = None
    category: Annotated[
        list[CategorySlug],
        Field(
            description=(
                "Category slug; repeat to match events in any listed category (OR matching)."
            ),
        ),
    ] = []
    when: Annotated[
        Literal["today", "weekend"] | None,
        Field(
            description=(
                "Preset date window in Europe/Bucharest: 'today' or 'weekend' "
                "(this Saturday–Sunday); matches overlapping events. "
                "Cannot be combined with date_from/date_to."
            ),
        ),
    ] = None
    date_from: Annotated[
        date | None,
        Field(
            description=(
                "Inclusive start date in Europe/Bucharest; events overlapping this date match."
            ),
        ),
    ] = None
    date_to: Annotated[
        date | None,
        Field(
            description=(
                "Inclusive end date in Europe/Bucharest; events overlapping this date match."
            ),
        ),
    ] = None
    free: Annotated[
        bool | None,
        Field(description="Filter by is_free exactly; null values match neither true nor false."),
    ] = None
    bbox: Annotated[
        str | None,
        Field(
            max_length=200,
            description=(
                "Geographic bounding box in the format min_lng,min_lat,max_lng,max_lat. "
                "Only events within these bounds are returned."
            ),
        ),
    ] = None

    @model_validator(mode="after")
    def check_date_window(self) -> "EventFilters":
        if self.when is not None and (self.date_from is not None or self.date_to is not None):
            raise ValueError("Use either when or date_from/date_to, not both.")
        if (
            self.date_from is not None
            and self.date_to is not None
            and self.date_to < self.date_from
        ):
            raise ValueError("date_to must be on or after date_from.")
        return self
