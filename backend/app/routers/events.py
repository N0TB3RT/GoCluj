from datetime import date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, literal, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.db import get_db
from app.models import Category, Event
from app.schemas import CategorySlug, EventOut, EventPage, VenueOut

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
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    q: str | None = Query(
        default=None,
        max_length=200,
        description=(
            "Optional case- and diacritic-insensitive search across titles, descriptions, "
            "and venue/location fields."
        ),
    ),
    category: list[CategorySlug] | None = Query(
        default=None,
        description="Category slug; repeat to match events in any listed category (OR matching).",
    ),
    when: Literal["today", "weekend"] | None = Query(
        default=None,
        description=(
            "Preset date window in Europe/Bucharest: 'today' or 'weekend' (this Saturday–Sunday); "
            "matches overlapping events. Cannot be combined with date_from/date_to."
        ),
    ),
    date_from: date | None = Query(
        default=None,
        description="Inclusive start date in Europe/Bucharest; events overlapping this date match.",
    ),
    date_to: date | None = Query(
        default=None,
        description="Inclusive end date in Europe/Bucharest; events overlapping this date match.",
    ),
    free: bool | None = Query(
        default=None,
        description="Filter by is_free exactly; null values match neither true nor false.",
    ),
    db: Session = Depends(get_db),
) -> EventPage:
    """Upcoming events (not yet ended), ordered by start time."""
    upcoming = func.coalesce(Event.end_at, Event.start_at) >= func.now()
    conditions: list[ColumnElement[bool]] = [upcoming]

    search_term = q.strip() if q is not None else ""
    if search_term:
        conditions.append(_event_search_filter(search_term))

    if category:
        category_slugs = [item.value for item in category]
        conditions.append(Event.categories.any(Category.slug.in_(category_slugs)))
    if free is not None:
        conditions.append(Event.is_free.is_(free))

    date_range_requested = date_from is not None or date_to is not None
    if when is not None and date_range_requested:
        raise HTTPException(
            status_code=422,
            detail="Use either when or date_from/date_to, not both.",
        )
    if date_from is not None and date_to is not None and date_to < date_from:
        raise HTTPException(status_code=422, detail="date_to must be on or after date_from.")

    if when == "today":
        start, end = _day_bounds(datetime.now(_BUCHAREST).date())
        _add_interval_filter(conditions, start, end)
    elif when == "weekend":
        start, end = _weekend_bounds(datetime.now(_BUCHAREST).date())
        _add_interval_filter(conditions, start, end)
    elif date_range_requested:
        start = _day_bounds(date_from)[0] if date_from is not None else None
        end = _day_bounds(date_to)[1] if date_to is not None else None
        _add_interval_filter(conditions, start, end)

    total = db.scalar(select(func.count()).select_from(Event).where(*conditions)) or 0
    events = db.scalars(
        select(Event)
        .where(*conditions)
        .order_by(Event.start_at, Event.id)
        .limit(limit)
        .offset(offset)
    ).all()
    return EventPage(
        items=[to_event_out(e) for e in events], total=total, limit=limit, offset=offset
    )


@router.get("/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)) -> EventOut:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return to_event_out(event)
