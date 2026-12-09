from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

import app.routers.events as events_router
from app.models import Category
from app.schemas.category import CATEGORIES, CATEGORY_NAMES
from tests.test_ingest import URL, make_event


def ingest(client, auth, *events):
    response = client.post(URL, json={"events": list(events)}, headers=auth)
    assert response.status_code == 200


def at(days: float) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


def test_past_events_hidden_from_list_but_visible_in_detail(client, auth):
    past = make_event("past", start_at=at(-5), end_at=at(-4))
    future = make_event("future", start_at=at(5))
    ingest(client, auth, past, future)

    page = client.get("/api/events").json()
    assert page["total"] == 1
    assert [e["title"] for e in page["items"]] == ["Title"]
    assert page["items"][0]["source_url"].endswith("/future")

    past_id = 1  # first ingested row; identities are reset between tests
    detail = client.get(f"/api/events/{past_id}")
    assert detail.status_code == 200
    assert detail.json()["source_url"].endswith("/past")


def test_event_still_running_is_listed(client, auth):
    running = make_event("run", start_at=at(-1), end_at=at(1))
    ingest(client, auth, running)
    assert client.get("/api/events").json()["total"] == 1


def test_ordering_pagination_and_total(client, auth):
    events = [make_event(f"e{i}", title=f"T{i}", start_at=at(10 - i)) for i in range(5)]
    ingest(client, auth, *events)

    page = client.get("/api/events?limit=2&offset=0").json()
    assert page["total"] == 5
    assert page["limit"] == 2 and page["offset"] == 0
    assert [e["title"] for e in page["items"]] == ["T4", "T3"]

    page = client.get("/api/events?limit=2&offset=2").json()
    assert [e["title"] for e in page["items"]] == ["T2", "T1"]

    page = client.get("/api/events?limit=2&offset=4").json()
    assert [e["title"] for e in page["items"]] == ["T0"]


def test_category_and_free_filters_preserve_pagination_total(client, auth):
    ingest(
        client,
        auth,
        make_event("party", title="Party", categories=["Party"], is_free=True),
        make_event("festival", title="Festival", categories=["Festival"], is_free=False),
        make_event("sport", title="Sport", categories=["Sport"], is_free=False),
        make_event("unknown-free", title="Unknown", categories=["Unknown"], is_free=None),
    )

    page = client.get(
        "/api/events",
        params=[("category", "party"), ("category", "festival"), ("limit", "1")],
    ).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    assert page["items"][0]["title"] == "Party"

    free = client.get("/api/events?free=true").json()
    assert [event["title"] for event in free["items"]] == ["Party"]
    paid = client.get("/api/events?free=false").json()
    assert {event["title"] for event in paid["items"]} == {"Festival", "Sport"}


def test_keyword_search_is_case_and_diacritic_insensitive_across_event_fields(client, auth):
    ingest(
        client,
        auth,
        make_event(
            "searchable",
            title="Festival de muzică",
            description="Concert pentru copii",
            venue={
                "name": "Sala Polivalentă",
                "address": "Strada Eroilor",
                "city": "Cluj-Napoca",
                "lat": 46.7,
                "lng": 23.6,
            },
        ),
        make_event(
            "other",
            title="Atelier de pictură",
            venue={
                "name": "Casa de Cultură",
                "address": "Strada Principală",
                "city": "Bistrița",
                "lat": 47.1,
                "lng": 24.5,
            },
        ),
        make_event("theater", title="Spectacol de teatru"),
        make_event("market", title="Târg de carte"),
    )

    for query in ("muzica", "MUZICĂ", "concert", "polivalenta", "eroilor"):
        page = client.get("/api/events", params={"q": query}).json()
        assert [event["title"] for event in page["items"]] == ["Festival de muzică"]

    cluj_events = client.get("/api/events", params={"q": "cluj"}).json()
    assert {event["title"] for event in cluj_events["items"]} == {
        "Festival de muzică",
        "Spectacol de teatru",
        "Târg de carte",
    }

    for query, title in (
        ("teatru", "Spectacol de teatru"),
        ("târg", "Târg de carte"),
        ("targ", "Târg de carte"),
    ):
        page = client.get("/api/events", params={"q": query}).json()
        assert [event["title"] for event in page["items"]] == [title]

    multiple_terms = client.get("/api/events", params={"q": "muzica copii"}).json()
    assert [event["title"] for event in multiple_terms["items"]] == ["Festival de muzică"]


def test_keyword_search_composes_with_filters_pagination_and_blank_query(client, auth):
    ingest(
        client,
        auth,
        make_event("party-1", title="Muzică în parc", categories=["Party"], is_free=True),
        make_event("party-2", title="Muzică la club", categories=["Party"], is_free=False),
        make_event("festival", title="Muzică la festival", categories=["Festival"], is_free=True),
    )

    page = client.get(
        "/api/events",
        params=[
            ("q", "muzica"),
            ("category", "party"),
            ("free", "true"),
            ("limit", "1"),
        ],
    ).json()
    assert page["total"] == 1
    assert [event["title"] for event in page["items"]] == ["Muzică în parc"]

    blank = client.get("/api/events", params={"q": "   "}).json()
    assert blank["total"] == 3


def test_today_and_weekend_filters_use_bucharest_calendar(client, auth, monkeypatch):
    bucharest = ZoneInfo("Europe/Bucharest")
    saturday = datetime(2030, 7, 6, tzinfo=bucharest)
    sunday = datetime(2030, 7, 7, tzinfo=bucharest)
    monday = datetime(2030, 7, 8, tzinfo=bucharest)

    def event_at(external_id, title, start, end):
        return make_event(
            external_id,
            title=title,
            start_at=start.isoformat(),
            end_at=end.isoformat(),
        )

    ingest(
        client,
        auth,
        event_at("saturday", "Saturday", saturday.replace(hour=11), saturday.replace(hour=13)),
        event_at("sunday", "Sunday", sunday.replace(hour=12), sunday.replace(hour=13)),
        event_at("monday", "Monday", monday, monday.replace(hour=1)),
    )

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2030, 7, 6, 12, tzinfo=tz)

    monkeypatch.setattr(events_router, "datetime", FrozenDateTime)

    today = client.get("/api/events?when=today").json()
    assert [event["title"] for event in today["items"]] == ["Saturday"]

    weekend = client.get("/api/events?when=weekend").json()
    assert {event["title"] for event in weekend["items"]} == {"Saturday", "Sunday"}


def test_date_range_includes_overlapping_events_and_rejects_conflicts(client, auth):
    bucharest = ZoneInfo("Europe/Bucharest")
    date_from = datetime.now(bucharest).date() + timedelta(days=3)
    overnight_start = datetime.combine(
        date_from - timedelta(days=1), time(23), tzinfo=bucharest
    )
    overnight_end = datetime.combine(date_from, time(1), tzinfo=bucharest)
    in_range_start = datetime.combine(date_from, time(12), tzinfo=bucharest)
    in_range_end = datetime.combine(date_from, time(13), tzinfo=bucharest)
    next_day_start = datetime.combine(date_from + timedelta(days=1), time.min, tzinfo=bucharest)

    ingest(
        client,
        auth,
        make_event(
            "overnight",
            title="Overnight",
            start_at=overnight_start.isoformat(),
            end_at=overnight_end.isoformat(),
        ),
        make_event(
            "in-range",
            title="In range",
            start_at=in_range_start.isoformat(),
            end_at=in_range_end.isoformat(),
        ),
        make_event(
            "next-day",
            title="Next day",
            start_at=next_day_start.isoformat(),
            end_at=(next_day_start + timedelta(hours=1)).isoformat(),
        ),
    )

    params = {"date_from": date_from.isoformat(), "date_to": date_from.isoformat()}
    page = client.get("/api/events", params=params).json()
    assert {event["title"] for event in page["items"]} == {"Overnight", "In range"}

    assert client.get("/api/events?when=today&date_from=2030-07-07").status_code == 422
    assert client.get("/api/events?when=tomorrow").status_code == 422
    assert client.get(
        "/api/events?date_from=2030-07-08&date_to=2030-07-07"
    ).status_code == 422


def test_limit_and_offset_validation(client):
    assert client.get("/api/events?limit=0").status_code == 422
    assert client.get("/api/events?limit=101").status_code == 422
    assert client.get("/api/events?offset=-1").status_code == 422


def test_event_shape(client, auth):
    ingest(
        client,
        auth,
        make_event(
            image_url="https://example.com/i.jpg", image_url_large="https://example.com/i-large.jpg"
        ),
    )
    item = client.get("/api/events").json()["items"][0]
    assert set(item) == {
        "id", "source_name", "source_url", "title", "description", "start_at", "end_at",
        "venue", "price_text", "is_free", "categories", "source_category", "image_url",
        "image_url_large",
    }  # fmt: skip
    assert item["venue"] == {
        "name": "Hall", "address": "Str. 1", "city": "Cluj-Napoca", "lat": 46.7, "lng": 23.6,
    }  # fmt: skip
    assert item["image_url_large"] == "https://example.com/i-large.jpg"
    assert datetime.fromisoformat(item["start_at"]).tzinfo is not None


def test_detail_404(client):
    response = client.get("/api/events/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Event not found"}


def test_categories_list_serves_official_catalog_independent_of_event_usage(client, db_session):
    noncanonical = Category(name="Retired", slug="retired", sort_order=0)
    db_session.add(noncanonical)
    db_session.commit()

    try:
        response = client.get("/api/categories")
        assert response.status_code == 200
        items = response.json()
        assert len(items) == 9
        assert [category["name"] for category in items] == list(CATEGORY_NAMES)
        assert [(c["name"], c["slug"]) for c in items] == list(CATEGORIES)
        names = [category["name"] for category in items]
        assert names.index("Concert") + 1 == names.index("Cultură")
        assert items[0]["name"] == "Party"
        assert items[-1]["name"] == "Altele"
    finally:
        db_session.delete(noncanonical)
        db_session.commit()


def test_openapi_documents_event_schema_and_filters(client):
    openapi = client.get("/openapi.json").json()
    schemas = openapi["components"]["schemas"]
    event_schema = schemas["EventOut"]

    assert event_schema["title"] == "Event"
    assert {"title", "description", "start_at", "end_at", "venue", "price_text", "is_free",
            "categories", "image_url", "source_name", "source_url"} <= set(
                event_schema["properties"]
            )
    assert event_schema["properties"]["source_url"]["format"] == "uri"
    assert event_schema["properties"]["categories"]["items"]["$ref"].endswith("/CategoryName")
    assert schemas["CategoryName"]["enum"] == list(CATEGORY_NAMES)
    ingest_categories = schemas["EventIngest"]["properties"]["categories"]
    assert ingest_categories["items"]["$ref"].endswith("/CategoryName")

    parameters = {
        parameter["name"]: parameter
        for parameter in openapi["paths"]["/api/events"]["get"]["parameters"]
    }
    assert {"q", "category", "when", "date_from", "date_to", "free"} <= set(parameters)
    assert not {"today", "weekend"} & set(parameters)
    category_items = parameters["category"]["schema"]["items"]
    assert category_items["$ref"].endswith("/CategorySlug")
    assert schemas["CategorySlug"]["enum"] == [slug for _, slug in CATEGORIES]
    date_schema = parameters["date_from"]["schema"]
    assert any(option.get("format") == "date" for option in date_schema["anyOf"])
    assert client.get("/api/events?category=unknown").status_code == 422
    assert client.get("/api/events?category=Party").status_code == 422


@pytest.mark.parametrize(
    ("query", "name"),
    [("today=true", "today"), ("weekend=true", "weekend"), ("catgory=party", "catgory")],
)
def test_unknown_query_parameters_are_rejected(client, query, name):
    response = client.get(f"/api/events?{query}")
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert any(
        error["loc"] == ["query", name] and error["type"] == "extra_forbidden"
        for error in errors
    )


def test_bbox_filters_events_by_coordinates(client, auth):
    ingest(
        client,
        auth,
        make_event(
            "inside",
            title="Inside",
            venue={"lat": 46.77, "lng": 23.59},
        ),
        make_event(
            "outside",
            title="Outside",
            venue={"lat": 46.90, "lng": 23.59},
        ),
        make_event(
            "boundary",
            title="Boundary",
            venue={"lat": 46.75, "lng": 23.55},
        ),
        make_event(
            "missing",
            title="Missing coordinates",
            venue={"lat": None, "lng": None},
        ),
        make_event(
            "partial",
            title="Partial coordinates",
            venue={"lat": 46.77, "lng": None},
        ),
    )

    response = client.get(
        "/api/events",
        params={"bbox": "23.55,46.75,23.63,46.80"},
    )

    assert response.status_code == 200

    page = response.json()

    assert page["total"] == 2
    assert {event["title"] for event in page["items"]} == {
        "Inside",
        "Boundary",
    }


@pytest.mark.parametrize(
    "bbox",
    [
        "",
        "23.55,46.75,23.63",
        "23.55,46.75,23.63,46.80,10",
        "abc,46.75,23.63,46.80",
        "23.63,46.75,23.55,46.80",
        "23.55,46.80,23.63,46.75",
        "-181,46.75,23.63,46.80",
        "23.55,46.75,181,46.80",
        "23.55,-91,23.63,46.80",
        "23.55,46.75,23.63,91",
        "nan,46.75,23.63,46.80",
        "23.55,46.75,inf,46.80",
        "-inf,46.75,23.63,46.80",
    ],
)
def test_bbox_rejects_invalid_values(client, bbox):
    response = client.get(
        "/api/events",
        params={"bbox": bbox},
    )

    assert response.status_code == 422


def test_bbox_combines_with_other_filters(client, auth):
    ingest(
        client,
        auth,
        make_event(
            "matching",
            title="Matching event",
            venue={"lat": 46.77, "lng": 23.59},
            categories=["Party"],
            is_free=True,
        ),
        make_event(
            "paid",
            venue={"lat": 46.77, "lng": 23.59},
            categories=["Party"],
            is_free=False,
        ),
        make_event(
            "sport",
            venue={"lat": 46.77, "lng": 23.59},
            categories=["Sport"],
            is_free=True,
        ),
        make_event(
            "outside",
            venue={"lat": 46.90, "lng": 23.59},
            categories=["Party"],
            is_free=True,
        ),
    )

    response = client.get(
        "/api/events",
        params={
            "bbox": "23.55,46.75,23.63,46.80",
            "category": "party",
            "free": "true",
        },
    )

    assert response.status_code == 200

    page = response.json()

    assert page["total"] == 1
    assert len(page["items"]) == 1
    assert page["items"][0]["title"] == "Matching event"


def test_bbox_pagination_and_total(client, auth):
    ingest(
        client,
        auth,
        make_event(
            "first",
            title="First",
            start_at=at(1),
            venue={"lat": 46.77, "lng": 23.59},
        ),
        make_event(
            "second",
            title="Second",
            start_at=at(2),
            venue={"lat": 46.78, "lng": 23.60},
        ),
        make_event(
            "third",
            title="Third",
            start_at=at(3),
            venue={"lat": 46.79, "lng": 23.61},
        ),
        make_event(
            "outside",
            start_at=at(1),
            venue={"lat": 46.90, "lng": 23.59},
        ),
    )

    response = client.get(
        "/api/events",
        params={
            "bbox": "23.55,46.75,23.63,46.80",
            "limit": 1,
            "offset": 1,
        },
    )

    assert response.status_code == 200

    page = response.json()

    assert page["total"] == 3
    assert page["limit"] == 1
    assert page["offset"] == 1
    assert len(page["items"]) == 1
    assert page["items"][0]["title"] == "Second"


def test_events_without_coordinates_remain_in_feed(client, auth):
    ingest(
        client,
        auth,
        make_event(
            "with-coordinates",
            venue={"lat": 46.77, "lng": 23.59},
        ),
        make_event(
            "without-coordinates",
            venue={"lat": None, "lng": None},
        ),
    )

    response = client.get("/api/events")

    assert response.status_code == 200
    assert response.json()["total"] == 2


def test_bbox_is_documented_in_openapi(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    parameters = response.json()["paths"]["/api/events"]["get"]["parameters"]

    bbox = next(
        parameter
        for parameter in parameters
        if parameter["name"] == "bbox"
    )

    assert bbox["in"] == "query"
    assert bbox["required"] is False
    assert "min_lng" in bbox["description"]


def test_bbox_combines_with_search_and_date_filters(client, auth):
    ingest(
        client,
        auth,
        make_event(
            "matching",
            title="Concert matching",
            start_at=at(2),
            venue={"lat": 46.77, "lng": 23.59},
        ),
        make_event(
            "wrong-search",
            title="Workshop",
            start_at=at(2),
            venue={"lat": 46.77, "lng": 23.59},
        ),
        make_event(
            "wrong-date",
            title="Concert later",
            start_at=at(10),
            venue={"lat": 46.77, "lng": 23.59},
        ),
        make_event(
            "outside",
            title="Concert outside",
            start_at=at(2),
            venue={"lat": 46.90, "lng": 23.59},
        ),
    )

    today = datetime.now(ZoneInfo("Europe/Bucharest")).date()

    response = client.get(
        "/api/events",
        params={
            "bbox": "23.55,46.75,23.63,46.80",
            "q": "concert",
            "date_from": (today + timedelta(days=1)).isoformat(),
            "date_to": (today + timedelta(days=3)).isoformat(),
        },
    )

    assert response.status_code == 200

    page = response.json()

    assert page["total"] == 1
    assert len(page["items"]) == 1
    assert page["items"][0]["title"] == "Concert matching"
