import logging
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from gocluj_scraper.spiders.startickets import (
    StarticketsSpider,
    clean_title,
    is_cancelled,
)

FIXTURES = Path(__file__).parent / "fixtures" / "startickets"
LISTING_URL = "https://www.startickets.ro/ro/evenimente/cluj-napoca"
DETAIL_URL = (
    "https://www.startickets.ro/ro/bilete/11866/"
    "regal-vienez-concert-extraordinar-de-craciun-cluj-napoca-ora-20-00"
)
START, END = "2026-12-16T20:00:00+02:00", "2026-12-16T22:00:00+02:00"


def load(fixture):
    return (FIXTURES / fixture).read_text(encoding="utf8")


def iso(days: int, hour: int) -> str:
    day = date.today() + timedelta(days=days)
    return f"{day.isoformat()}T{hour:02d}:00:00+02:00"


def detail_page(fake_response, start=None, end=None, **replace):
    body = load("detail.html").replace(START, start or iso(3, 20)).replace(END, end or iso(3, 22))
    for old, new in replace.items():
        body = body.replace(old, new)
    return fake_response(DETAIL_URL, body=body)


def stat(spider, key):
    return spider.crawler.stats.get_value(f"events/{key}")


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("REGAL VIENEZ – CONCERT - Cluj Napoca - ora 20:00", "REGAL VIENEZ – CONCERT"),
        ("CARMINA BURANA – Cluj Napoca", "CARMINA BURANA"),
        ("O scrisoare pierduta - CLuj Napoca", "O scrisoare pierduta"),
        ("Rasputin - Cluj-Napoca", "Rasputin"),
        ("Cluj Napoca", "Cluj Napoca"),
        ("Turneu Cluj Napoca 2026", "Turneu Cluj Napoca 2026"),
    ],
)
def test_clean_title(raw, expected):
    assert clean_title(raw) == expected


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (("ROATA VIETII - Cluj Napoca - ANULAT",), True),
        ((None, "https://www.startickets.ro/ro/bilete/1/roata-vietii-anulat"), True),
        (("Concert anulată",), True),
        (("Spargatorul de nuci", "https://x/ro/bilete/2/spargatorul-de-nuci"), False),
        (("Anulatorii",), False),
    ],
)
def test_is_cancelled(texts, expected):
    assert is_cancelled(*texts) is expected


def test_parse_follows_unique_active_events_and_next_page(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    requests = list(spider.parse(fake_response(LISTING_URL, body=load("listing_p1.html"))))
    details, (next_page,) = requests[:-1], requests[-1:]
    assert [r.cb_kwargs["external_id"] for r in details] == ["13571", "12358", "13574", "13010"]
    assert details[0].url == "https://www.startickets.ro/ro/bilete/13571/spargatorul-de-nuci-cluj-napoca"
    assert next_page.url == LISTING_URL + "/pagina/2"
    assert next_page.cb_kwargs == {"page": 2}
    assert stat(spider, "cancelled") == 1


def test_parse_last_page_stops(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    response = fake_response(LISTING_URL + "/pagina/2", body=load("listing_p2.html"))
    requests = list(spider.parse(response, page=2))
    assert [r.cb_kwargs["external_id"] for r in requests] == ["13620", "13703"]


def test_parse_respects_max_pages(make_spider, fake_response):
    spider = make_spider(StarticketsSpider, max_pages="1")
    requests = list(spider.parse(fake_response(LISTING_URL, body=load("listing_p1.html"))))
    assert all("page" not in r.cb_kwargs for r in requests)


def test_parse_logs_error_on_empty_first_page(make_spider, fake_response, caplog):
    spider = make_spider(StarticketsSpider)
    with caplog.at_level(logging.ERROR):
        assert list(spider.parse(fake_response(LISTING_URL, body="<html></html>"))) == []
    assert "listing has no events" in caplog.text


def test_parse_event_maps_jsonld_and_page_description(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    (item,) = spider.parse_event(detail_page(fake_response), external_id="11866")
    start = datetime.fromisoformat(item["start_at"])
    assert item["external_id"] == "11866"
    assert item["source_name"] == "StarTickets"
    assert item["source_url"] == DETAIL_URL
    assert item["title"] == "REGAL VIENEZ – CONCERT EXTRAORDINAR DE CRACIUN"
    assert (start.date(), start.hour) == (date.today() + timedelta(days=3), 20)
    assert datetime.fromisoformat(item["end_at"]).hour == 22
    assert item["venue"] == {
        "name": "Casa de Cultura a Studentilor Dumitru Farcas",
        "address": "Strada Piata Lucian Blaga Nr.1-3, Cluj-Napoca",
        "city": "Cluj-Napoca",
        "lat": 46.7667507,
        "lng": 23.5839867,
    }
    assert item["price_text"] == "246.75 - 299.25 RON"
    assert item["is_free"] is False
    assert "INSTRUMENTIȘTI DIN DOUĂ ORCHESTRE" in item["description"]
    assert "…" not in item["description"] and "<" not in item["description"]
    assert item["source_category"] == "MusicEvent"
    assert "Concert" in item["categories"]
    assert item["image_url"].startswith("https://www.startickets.ro/image_proxy.php?img=")
    assert item["image_url_large"] == item["image_url"]


def test_parse_event_falls_back_to_jsonld_description_and_url_id(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    response = detail_page(fake_response, **{'class="epgreleasetext"': 'class="other"'})
    (item,) = spider.parse_event(response)
    assert item["external_id"] == "11866"
    assert item["description"].endswith("ORCHESTRA DI TEAT…")


def test_parse_event_skips_cancelled_marked_only_in_title(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    url = "https://www.startickets.ro/ro/bilete/12471/roata-vietii-cluj-napoca-anulat"
    body = load("detail_cancelled.html")
    assert "EventScheduled" in body
    assert list(spider.parse_event(fake_response(url, body=body), external_id="12471")) == []
    assert stat(spider, "cancelled") == 1


def test_parse_event_skips_status_cancelled(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    response = detail_page(fake_response, EventScheduled="EventCancelled")
    assert list(spider.parse_event(response, external_id="11866")) == []
    assert stat(spider, "cancelled") == 1


def test_parse_event_skips_other_city(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    city = '"addressLocality":"Cluj-Napoca"'
    response = detail_page(fake_response, **{city: city.replace("Cluj-Napoca", "Turda")})
    assert list(spider.parse_event(response, external_id="11866")) == []
    assert stat(spider, "not_cluj") == 1


def test_parse_event_skips_past(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    response = detail_page(fake_response, start=iso(-3, 20), end=iso(-3, 22))
    assert list(spider.parse_event(response, external_id="11866")) == []
    assert stat(spider, "past") == 1


def test_parse_event_without_jsonld(make_spider, fake_response):
    spider = make_spider(StarticketsSpider)
    assert list(spider.parse_event(fake_response(DETAIL_URL, body="<html></html>"))) == []
    assert stat(spider, "no_jsonld") == 1
