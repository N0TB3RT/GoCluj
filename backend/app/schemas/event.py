from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.schemas.category import CategoryName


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
