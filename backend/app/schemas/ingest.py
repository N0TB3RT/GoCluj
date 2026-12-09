from typing import Annotated, Any

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.schemas.category import CATEGORY_NAMES, CategoryName


class VenueIngest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Annotated[str | None, Field(max_length=255)] = None
    address: Annotated[str | None, Field(max_length=255)] = None
    city: Annotated[str | None, Field(max_length=100)] = None
    lat: Annotated[float | None, Field(ge=-90, le=90)] = None
    lng: Annotated[float | None, Field(ge=-180, le=180)] = None


class EventIngest(BaseModel):
    """One scraped event. Mirrors the scraper's `Event` model field for field."""

    model_config = ConfigDict(extra="forbid")

    source_name: Annotated[str, Field(min_length=1, max_length=100)]
    source_url: Annotated[HttpUrl, Field(max_length=1000)]
    external_id: Annotated[str, Field(min_length=1, max_length=255)]
    title: Annotated[str, Field(min_length=1, max_length=500)]
    description: str | None = None
    start_at: AwareDatetime
    end_at: AwareDatetime | None = None
    venue: VenueIngest = Field(default_factory=VenueIngest)
    price_text: Annotated[str | None, Field(max_length=200)] = None
    is_free: bool | None = None
    categories: list[CategoryName] = Field(
        default_factory=list,
        description="Official category names; unknown names are ignored.",
    )
    source_category: Annotated[str | None, Field(max_length=100)] = None
    image_url: Annotated[HttpUrl | None, Field(max_length=1000)] = None
    image_url_large: Annotated[HttpUrl | None, Field(max_length=1000)] = None

    @field_validator("categories", mode="before")
    @classmethod
    def ignore_unknown_categories(cls, value: Any) -> Any:
        if not isinstance(value, list):
            return value
        return [
            category
            for category in value
            if not isinstance(category, str) or category in CATEGORY_NAMES
        ]

    @model_validator(mode="after")
    def end_not_before_start(self) -> "EventIngest":
        if self.end_at is not None and self.end_at < self.start_at:
            raise ValueError("end_at must be on or after start_at")
        return self


class IngestRequest(BaseModel):
    events: Annotated[list[EventIngest], Field(max_length=500)]


class IngestResult(BaseModel):
    received: int
    created: int
    updated: int
