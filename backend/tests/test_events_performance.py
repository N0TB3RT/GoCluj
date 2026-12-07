from datetime import datetime, time, timedelta
from statistics import median
from time import perf_counter
from zoneinfo import ZoneInfo

from sqlalchemy import insert, select
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from app.models import Category, Event, event_categories

_BUCHAREST = ZoneInfo("Europe/Bucharest")
_EVENT_COUNT = 5_000
_LATENCY_LIMIT_SECONDS = 0.3


def test_filtered_events_response_under_300ms_with_representative_postgres_data(
    client: TestClient,
    db_session: Session,
):
    target_date = (datetime.now(_BUCHAREST) + timedelta(days=14)).date()
    event_start = datetime.combine(target_date, time(12), tzinfo=_BUCHAREST)
    party_id = db_session.scalar(select(Category.id).where(Category.name == "Party"))
    assert party_id is not None

    db_session.execute(
        insert(Event),
        [
            {
                "id": event_id,
                "source_name": "Performance test",
                "external_id": f"perf-{event_id}",
                "source_url": f"https://example.com/events/{event_id}",
                "title": f"Performance event {event_id}",
                "start_at": event_start,
                "is_free": event_id % 2 == 0,
            }
            for event_id in range(1, _EVENT_COUNT + 1)
        ],
    )
    db_session.execute(
        insert(event_categories),
        [
            {"event_id": event_id, "category_id": party_id}
            for event_id in range(1, _EVENT_COUNT + 1)
            if event_id % 4 == 0
        ],
    )
    db_session.commit()

    params = {
        "category": "party",
        "date_from": target_date.isoformat(),
        "date_to": target_date.isoformat(),
        "free": "true",
        "limit": 20,
        "offset": 0,
    }

    warmup = client.get("/api/events", params=params)
    assert warmup.status_code == 200
    assert warmup.json()["total"] == _EVENT_COUNT // 4
    assert len(warmup.json()["items"]) == 20

    latencies = []
    for _ in range(3):
        started = perf_counter()
        response = client.get("/api/events", params=params)
        latencies.append(perf_counter() - started)
        assert response.status_code == 200

    median_latency = median(latencies)
    assert median_latency < _LATENCY_LIMIT_SECONDS, (
        f"Median filtered response was {median_latency * 1000:.1f} ms; "
        f"expected under {_LATENCY_LIMIT_SECONDS * 1000:.0f} ms."
    )
    print(
        f"PostgreSQL filter benchmark: {_EVENT_COUNT:,} events, "
        f"median {median_latency * 1000:.1f} ms."
    )
