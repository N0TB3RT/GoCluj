from datetime import date, datetime, time, timedelta
from math import isfinite
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.db import get_db
from app.models import Category, Event
from app.schemas import EventFilters, EventOut, EventPage, VenueOut

router = APIRouter(prefix="/api/events", tags=["events"])
_BUCHAREST = ZoneInfo("Europe/Bucharest")


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=_BUCHAREST)
    return start, datetime.combine(day + timedelta(days=1), time.min, tzinfo=_BUCHAREST)


def _weekend_bounds(today: date) -> tuple[datetime, datetime]:
    if today.weekday() == 6:
        saturday = today - timedelta(days=1)
    else:
        saturday = today + timedelta(days=(5 - today.weekday()) % 7)
    saturday_start, _ = _day_bounds(saturday)
    _, monday_start = _day_bounds(saturday + timedelta(days=1))
    return saturday_start, monday_start


def _add_interval_filter(
    conditions: list[ColumnElement[bool]],
    start: datetime | None,
    end: datetime | None,
) -> None:
    event_end = func.coalesce(Event.end_at, Event.start_at)
    if start is not None:
        conditions.append(event_end >= start)
    if end is not None:
        conditions.append(Event.start_at < end)


def _event_search_filter(query: str) -> ColumnElement[bool]:
    searchable_text = func.concat_ws(
        " ",
        Event.title,
        Event.description,
        Event.venue_name,
        Event.venue_address,
        Event.venue_city,
    )
    document = func.to_tsvector("simple", func.unaccent(searchable_text))
    terms = func.plainto_tsquery("simple", func.unaccent(literal(query)))
    return document.op("@@")(terms)


def _parse_bbox(bbox: str) -> tuple[float, float, float, float]:
    try:
        min_lng, min_lat, max_lng, max_lat = map(float, bbox.split(","))
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="bbox must contain four numbers: min_lng,min_lat,max_lng,max_lat.",
        ) from None

    if not all(isfinite(value) for value in (min_lng, min_lat, max_lng, max_lat)):
        raise HTTPException(
            status_code=422,
            detail="bbox coordinates must be finite numbers.",
        )

    if not -180 <= min_lng <= max_lng <= 180:
        raise HTTPException(
            status_code=422,
            detail="bbox longitude bounds must be ordered and within [-180, 180].",
        )

    if not -90 <= min_lat <= max_lat <= 90:
        raise HTTPException(
            status_code=422,
            detail="bbox latitude bounds must be ordered and within [-90, 90].",
        )

    return min_lng, min_lat, max_lng, max_lat


def to_event_out(event: Event) -> EventOut:
    return EventOut(
        id=event.id,
        source_name=event.source_name,
        source_url=event.source_url,
        title=event.title,
        description=event.description,
        start_at=event.start_at,
        end_at=event.end_at,
        venue=VenueOut(
            name=event.venue_name,
            address=event.venue_address,
            city=event.venue_city,
            lat=event.lat,
            lng=event.lng,
        ),
        price_text=event.price_text,
        is_free=event.is_free,
        categories=[category.name for category in event.categories],
        source_category=event.source_category,
        image_url=event.image_url,
        image_url_large=event.image_url_large,
    )


@router.get("", response_model=EventPage)
def list_events(
    filters: Annotated[EventFilters, Query()],
    db: Session = Depends(get_db),
) -> EventPage:
    """Upcoming events (not yet ended), ordered by start time."""
    upcoming = func.coalesce(Event.end_at, Event.start_at) >= func.now()
    conditions: list[ColumnElement[bool]] = [upcoming]

    search_term = filters.q.strip() if filters.q is not None else ""
    if search_term:
        conditions.append(_event_search_filter(search_term))

    if filters.category:
        category_slugs = [item.value for item in filters.category]
        conditions.append(Event.categories.any(Category.slug.in_(category_slugs)))
    if filters.free is not None:
        conditions.append(Event.is_free.is_(filters.free))
    if filters.bbox is not None:
        min_lng, min_lat, max_lng, max_lat = _parse_bbox(filters.bbox)
        conditions.append(Event.lng.between(min_lng, max_lng))
        conditions.append(Event.lat.between(min_lat, max_lat))

    date_from, date_to = filters.date_from, filters.date_to
    if filters.when == "today":
        start, end = _day_bounds(datetime.now(_BUCHAREST).date())
        _add_interval_filter(conditions, start, end)
    elif filters.when == "weekend":
        start, end = _weekend_bounds(datetime.now(_BUCHAREST).date())
        _add_interval_filter(conditions, start, end)
    elif date_from is not None or date_to is not None:
        start = _day_bounds(date_from)[0] if date_from is not None else None
        end = _day_bounds(date_to)[1] if date_to is not None else None
        _add_interval_filter(conditions, start, end)

    total = db.scalar(select(func.count()).select_from(Event).where(*conditions)) or 0
    events = db.scalars(
        select(Event)
        .where(*conditions)
        .order_by(Event.start_at, Event.id)
        .limit(filters.limit)
        .offset(filters.offset)
    ).all()
    return EventPage(
        items=[to_event_out(e) for e in events],
        total=total,
        limit=filters.limit,
        offset=filters.offset,
    )


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)) -> EventOut:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return to_event_out(event)
