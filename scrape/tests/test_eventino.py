import asyncio
import copy
import json
import logging
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from gocluj_scraper.spiders.eventino import CITY_URL, EventinoSpider, _venue_name

FIXTURES = Path(__file__).parent / "fixtures" / "eventino"
DETAIL_URL = "https://www.eventino.co/startup-a-la-cluj-december-edition/1814"


def load(fixture):
    return json.loads((FIXTURES / fixture).read_text(encoding="utf8"))


def upcoming():
    return load("cluj.json")["props"]["pageProps"]["events"]["upcoming"]


def detail():
    return load("detail.json")["props"]["pageProps"]["event"]


def next_html(page_props: dict) -> str:
    data = {"props": {"pageProps": page_props}, "page": "/"}
    payload = json.dumps(data, ensure_ascii=False)
    script = f'<script id="__NEXT_DATA__" type="application/json">{payload}</script>'
    return f"<html><head>{script}</head></html>"


def future_day(days: int) -> str:
    return (date.today() + timedelta(days=days)).isoformat()


def with_dates(event: dict, start_days=3, end_days=3) -> dict:
    event = copy.deepcopy(event)
    event["start_date"], event["end_date"] = future_day(start_days), future_day(end_days)
    return event


def stat(spider, key):
    return spider.crawler.stats.get_value(f"events/{key}")


def run_parse(spider, fake_response, items):
    response = fake_response(CITY_URL, body=next_html({"events": {"upcoming": items}}))
    return list(spider.parse(response))


def run_event(spider, fake_response, item, event=None):
    response = fake_response(DETAIL_URL, body=next_html({"event": event} if event else {}))
    return list(spider.parse_event(response, item=item))


def test_start_requests_city_page(make_spider):
    spider = make_spider(EventinoSpider)

    async def first():
        return [request async for request in spider.start()]

    (request,) = asyncio.run(first())
    assert request.url == "https://www.eventino.co/events/romania/cluj-napoca"


def test_parse_follows_each_cluj_event(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    requests = run_parse(spider, fake_response, upcoming())
    assert [r.url for r in requests] == [
        "https://www.eventino.co/startup-a-la-cluj-december-edition/1814",
        "https://www.eventino.co/dc-009-guided-by-feeling-w-victor-cuc-mire/1844",
        "https://www.eventino.co/the-woman-days-2027/1383",
    ]
    assert requests[0].cb_kwargs["item"]["id"] == 1814


def test_parse_skips_non_cluj_online_drafts_and_duplicates(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    base = upcoming()[0]
    other_city = {**base, "id": 1, "region": "Iași"}
    online = {**base, "id": 2, "event_location_type": "online"}
    draft = {**base, "id": 3, "in_draft": True}
    private = {**base, "id": 4, "type": "PRIVATE"}
    requests = run_parse(spider, fake_response, [base, base, other_city, online, draft, private])
    assert len(requests) == 1
    assert stat(spider, "not_cluj") == 1
    assert stat(spider, "online") == 1
    assert stat(spider, "not_public") == 2


def test_parse_logs_error_without_candidates(make_spider, fake_response, caplog):
    spider = make_spider(EventinoSpider)
    with caplog.at_level(logging.ERROR):
        assert run_parse(spider, fake_response, []) == []
    assert "no Cluj candidates" in caplog.text


def test_parse_raises_without_next_data(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    with pytest.raises(ValueError, match="__NEXT_DATA__"):
        list(spider.parse(fake_response(CITY_URL, body="<html></html>")))


def test_parse_event_maps_detail_fields(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    item, event = with_dates(upcoming()[0]), with_dates(detail())
    (result,) = run_event(spider, fake_response, item, event)
    start = datetime.fromisoformat(result["start_at"])
    assert result["external_id"] == "1814"
    assert result["source_name"] == "Eventino"
    assert result["source_url"] == DETAIL_URL
    assert result["title"] == "Startup á la Cluj | December edition"
    assert "Founders Hive" in result["description"]
    assert start.date().isoformat() == future_day(3)
    assert (start.hour, start.minute) == (18, 0)
    assert start.utcoffset() in (timedelta(hours=2), timedelta(hours=3))
    assert datetime.fromisoformat(result["end_at"]).hour == 21
    assert result["venue"] == {
        "name": "Strada 13 Septembrie 12A",
        "address": "Strada 13 Septembrie 12A",
        "city": "Cluj-Napoca",
        "lat": 46.7756926,
        "lng": 23.6011376,
    }
    assert result["price_text"] == "0 RON"
    assert result["is_free"] is True
    assert result["source_category"] == "Career & Business"
    assert "Tech & Meetups" in result["categories"]
    assert result["image_url"] == upcoming()[0]["images"][0]
    assert stat(spider, "valid") == 1


def test_parse_event_price_range_and_overnight_end(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    item = with_dates(upcoming()[1], start_days=3, end_days=4)
    (result,) = run_event(spider, fake_response, item)
    assert result["price_text"] == "50 - 100 RON"
    assert result["is_free"] is False
    assert result["source_category"] == "Party"
    end = datetime.fromisoformat(result["end_at"])
    assert (end.date().isoformat(), end.hour) == (future_day(4), 4)


def test_parse_event_tba_time_uses_dates_and_active_tickets(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    item = with_dates(upcoming()[2], start_days=10, end_days=12)
    (result,) = run_event(spider, fake_response, item)
    start = datetime.fromisoformat(result["start_at"])
    end = datetime.fromisoformat(result["end_at"])
    assert (start.date().isoformat(), start.hour, start.minute) == (future_day(10), 0, 0)
    assert (end.date().isoformat(), end.hour, end.minute) == (future_day(12), 23, 59)
    assert result["price_text"] == "190 - 490 RON"
    assert stat(spider, "time_tba") == 1
    # The address is only the city: no venue name.
    assert result["venue"]["name"] is None
    assert result["venue"]["address"] == "Cluj-Napoca"


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("Wonderland, Strada Dianei 72", "Wonderland"),
        ("Students’ House of Culture, Strada Republicii 8", "Students’ House of Culture"),
        ("Bulevardul Eroilor 9", "Bulevardul Eroilor 9"),
        ("Cluj-Napoca", None),
        ("cluj-napoca, Romania", None),
        (None, None),
    ],
)
def test_venue_name_from_address(address, expected):
    assert _venue_name(address, "Cluj-Napoca") == expected


def test_parse_event_skips_cancelled(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    event = {**with_dates(detail()), "is_cancelled": True}
    assert run_event(spider, fake_response, with_dates(upcoming()[0]), event) == []
    assert stat(spider, "cancelled") == 1


def test_parse_event_skips_past(make_spider, fake_response):
    spider = make_spider(EventinoSpider)
    event = with_dates(detail(), start_days=-3, end_days=-3)
    assert run_event(spider, fake_response, upcoming()[0], event) == []
    assert stat(spider, "past") == 1
