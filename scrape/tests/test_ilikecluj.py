import asyncio
import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from scrapy.http import Request, TextResponse

from gocluj_scraper.spiders.ilikecluj import (
    CALENDAR_URL,
    IlikeclujSpider,
    fix_date,
    posts_url,
)

FIXTURES = Path(__file__).parent / "fixtures" / "ilikecluj"
DETAIL_URL = "https://ilikecluj.ro/events/carmina-burana/"
NO_LOCATION_URL = "https://ilikecluj.ro/events/winter-dream-floresti-2026/"


def load(fixture):
    return (FIXTURES / fixture).read_text(encoding="utf8")


def json_response(url, data):
    body = json.dumps(data).encode("utf8")
    return TextResponse(url=url, body=body, encoding="utf8", request=Request(url))


def eventon(days: int, hour: int) -> str:
    """A future date written the way EventON writes it (unpadded, fixed offset)."""
    day = date.today() + timedelta(days=days)
    return f"{day.year}-{day.month}-{day.day}T{hour}:00+2:00"


def detail_page(
    fake_response, fixture="detail.html", url=DETAIL_URL, start=None, end=None, **replace
):
    body = load(fixture)
    old_start, old_end = {
        "detail.html": ("2026-12-9T19:00+2:00", "2026-12-9T21:00+2:00"),
        "detail_no_location.html": ("2026-11-30T18:00+2:00", "2027-1-3T22:00+2:00"),
    }[fixture]
    body = body.replace(old_start, start or eventon(3, 19)).replace(old_end, end or eventon(3, 21))
    for old, new in replace.items():
        body = body.replace(old, new)
    return fake_response(url, body=body)


def stat(spider, key):
    return spider.crawler.stats.get_value(f"events/{key}")


def spider_with_types(make_spider, **kwargs):
    spider = make_spider(IlikeclujSpider, **kwargs)
    types = json.loads(load("event_type.json"))
    list(spider.parse_types(json_response("https://ilikecluj.ro/wp-json/wp/v2/event_type", types)))
    return spider


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-12-9T19:00+2:00", "2026-12-09T19:00:00"),
        ("2027-1-3T22:00+2:00", "2027-01-03T22:00:00"),
        ("2026-7-1T9:30+3:00", "2026-07-01T09:30:00"),
        ("2026-12-09T19:00:00Z", "2026-12-09T19:00:00"),
        ("2026-12-9", "2026-12-09"),
        ("9 decembrie 2026", "9 decembrie 2026"),
        (None, None),
    ],
)
def test_fix_date(raw, expected):
    assert fix_date(raw) == expected


def test_start_requests_event_types(make_spider):
    spider = make_spider(IlikeclujSpider)

    async def first():
        return [request async for request in spider.start()]

    (request,) = asyncio.run(first())
    assert request.url.startswith("https://ilikecluj.ro/wp-json/wp/v2/event_type?")


def test_parse_types_requests_calendar(make_spider):
    spider = make_spider(IlikeclujSpider)
    types = json.loads(load("event_type.json"))
    (request,) = spider.parse_types(json_response("https://ilikecluj.ro/x", types))
    assert spider.event_types[6686] == "Cultura"
    assert request.url == CALENDAR_URL


def test_parse_calendar_requests_posts_once_per_event(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    (request,) = spider.parse(fake_response(CALENDAR_URL, body=load("calendar.html")))
    url = urlsplit(request.url)
    assert url.path == "/wp-json/wp/v2/ajde_events"
    assert parse_qs(url.query)["include"] == ["39416,39587,39634"]


def test_parse_calendar_batches_ids(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    rows = "".join(
        f'<div class="eventon_list_event" data-event_id="{i}"></div>' for i in range(1, 151)
    )
    requests = list(spider.parse(fake_response(CALENDAR_URL, body=f"<html>{rows}</html>")))
    batches = [parse_qs(urlsplit(r.url).query)["include"][0].split(",") for r in requests]
    assert [len(b) for b in batches] == [100, 50]


def test_parse_calendar_logs_error_when_empty(make_spider, fake_response, caplog):
    spider = make_spider(IlikeclujSpider)
    with caplog.at_level(logging.ERROR):
        assert list(spider.parse(fake_response(CALENDAR_URL, body="<html></html>"))) == []
    assert "calendar has no events" in caplog.text


def test_parse_posts_follows_links_with_category(make_spider):
    spider = spider_with_types(make_spider)
    posts = json.loads(load("events.json"))
    requests = list(spider.parse_posts(json_response(posts_url(["1"]), posts)))
    assert [r.url for r in requests] == [p["link"] for p in posts]
    assert requests[1].cb_kwargs == {"post_id": 39587, "category": "Cultura"}
    assert requests[0].cb_kwargs["category"] == "Timp Liber"


def test_parse_event_maps_jsonld(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    response = detail_page(fake_response)
    (item,) = spider.parse_event(response, post_id=39587, category="Cultura")
    start = datetime.fromisoformat(item["start_at"])
    assert item["external_id"] == "39587_0"
    assert item["source_name"] == "I Like Cluj"
    assert item["source_url"] == DETAIL_URL
    assert item["title"] == "Carmina Burana"
    assert (start.date(), start.hour) == (date.today() + timedelta(days=3), 19)
    assert start.utcoffset() in (timedelta(hours=2), timedelta(hours=3))
    assert datetime.fromisoformat(item["end_at"]).hour == 21
    assert item["venue"]["name"] == "Casa de Cultura a Studentilor"
    assert item["venue"]["address"] == "Piața Lucian Blaga, nr. 1-3"
    assert item["venue"]["city"] == "Cluj-Napoca"
    assert "<" not in item["description"] and "Musical Extravaganza" in item["description"]
    assert item["source_category"] == "Cultura"
    assert "Cultură" in item["categories"]
    assert item["image_url"] == "https://ilikecluj.ro/wp-content/uploads/2026/12/carmina-burana.jpeg"
    assert item["image_url_large"] == item["image_url"]
    assert item["price_text"] is None


def test_parse_event_without_location_keeps_venue_empty(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    response = detail_page(
        fake_response, "detail_no_location.html", NO_LOCATION_URL, eventon(-5, 18), eventon(20, 22)
    )
    (item,) = spider.parse_event(response, post_id=39416, category="Timp Liber")
    assert item["external_id"] == "39416_0"
    assert item["venue"] == {"name": None, "address": None, "city": None, "lat": None, "lng": None}
    assert datetime.fromisoformat(item["end_at"]).date() == date.today() + timedelta(days=20)


def test_parse_event_skips_cancelled(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    response = detail_page(fake_response, **{"EventScheduled": "EventCancelled"})
    assert list(spider.parse_event(response, post_id=39587)) == []
    assert stat(spider, "cancelled") == 1


def test_parse_event_skips_past(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    response = detail_page(fake_response, start=eventon(-3, 19), end=eventon(-3, 21))
    assert list(spider.parse_event(response, post_id=39587)) == []
    assert stat(spider, "past") == 1


def test_parse_event_without_jsonld(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    response = fake_response(DETAIL_URL, body="<html><head></head></html>")
    assert list(spider.parse_event(response, post_id=1)) == []
    assert stat(spider, "no_jsonld") == 1


def test_parse_event_falls_back_to_post_id(make_spider, fake_response):
    spider = make_spider(IlikeclujSpider)
    response = detail_page(fake_response, **{'"@id": "event_39587_0",': ""})
    (item,) = spider.parse_event(response, post_id=39587, category=None)
    assert item["external_id"] == "39587"
