"""Spider for Eventino (https://www.eventino.co) - Cluj-Napoca events.

The site is a Next.js app whose pages embed their data as JSON in
``<script id="__NEXT_DATA__">``. We read that JSON from the public HTML pages only;
``/api/`` is disallowed by robots.txt and never requested. Flow:

1. ``start``: GET the Cluj city page (``/events/romania/cluj-napoca``). Its
   ``pageProps.events.upcoming`` holds every upcoming Cluj event (no pagination).
2. ``parse``: drop drafts, private, online and non-Cluj items, then request each
   detail page ``/<slug>/<id>``.
3. ``parse_event``: the detail ``pageProps.event`` adds the full description and the
   cancelled flag. Dates are local wall-clock dates and times (Europe/Bucharest); when
   ``time_is_tba`` is set only the dates are used.

Only the keys named below are read; organizer and attendee data are never stored.
Unexpected page shapes raise, so the run fails visibly.
"""

import json

import scrapy

from gocluj_scraper.parsing.text import format_price, is_cluj, strip_accents
from gocluj_scraper.spiders.base import BaseEventSpider

BASE_URL = "https://www.eventino.co"
CITY_URL = BASE_URL + "/events/romania/cluj-napoca"


def page_props(response) -> dict:
    """The ``props.pageProps`` object of a Next.js page; raises if it is missing."""
    raw = response.css("script#__NEXT_DATA__::text").get()
    if not raw:
        raise ValueError(f"no __NEXT_DATA__ in {response.url}")
    return json.loads(raw)["props"]["pageProps"]


def event_url(event: dict) -> str:
    return f"{BASE_URL}/{event['slug']}/{event['id']}"


def _when(day: str | None, time: str | None, tba: bool) -> str | None:
    """ISO text for ``make_event``: date only when the time is TBA or missing."""
    if not day:
        return None
    return day if tba or not time else f"{day}T{time}"


def _address(text: str | None) -> str | None:
    """Drop repeated parts: the site joins the formatted and the typed address
    ("Strada Universității 8, Strada Universitatii 8")."""
    parts, seen = [], set()
    for part in (text or "").split(","):
        key = strip_accents(part).casefold().strip()
        if key and key not in seen:
            seen.add(key)
            parts.append(part.strip())
    return ", ".join(parts) or None


def _venue_name(address: str | None, city: str | None) -> str | None:
    """Eventino has no venue name: use the first part of the address ("Wonderland" from
    "Wonderland, Strada Dianei 72", else the street), never the bare city."""
    first = (address or "").split(",")[0].strip()
    if not first or strip_accents(first).casefold() == strip_accents(city or "").casefold():
        return None
    return first


def _category(categories) -> str | None:
    """First category name; the list page gives strings, the detail page dicts."""
    for category in categories or []:
        name = category.get("name") if isinstance(category, dict) else category
        if isinstance(name, str) and name.strip():
            return name
    return None


def _price_text(ticket_types, currency: str | None) -> str | None:
    prices = [
        t.get("price")
        for t in ticket_types or []
        if t.get("is_active", True) and not t.get("is_archived")
    ]
    return format_price(prices, currency)


def _image(event: dict) -> str | None:
    images = sorted(event.get("event_images") or [], key=lambda i: i.get("order") or 0)
    urls = [i.get("image") for i in images] + list(event.get("images") or [])
    return next((u for u in urls if isinstance(u, str) and u), None)


class EventinoSpider(BaseEventSpider):
    name = "eventino"
    source_name = "Eventino"
    allowed_domains = ["eventino.co"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._seen: set[int] = set()

    async def start(self):
        yield scrapy.Request(CITY_URL, callback=self.parse)

    def parse(self, response):
        items = page_props(response)["events"]["upcoming"]
        candidates = 0
        for item in items:
            url = event_url(item)
            if item["id"] in self._seen:
                continue
            self._seen.add(item["id"])
            if item.get("in_draft") or item.get("type", "PUBLIC") != "PUBLIC":
                self.skip("not_public", url)
            elif item.get("event_location_type", "physical") != "physical":
                self.skip("online", url)
            elif not is_cluj(item.get("region")):
                self.skip("not_cluj", url)
            else:
                candidates += 1
                yield response.follow(url, self.parse_event, cb_kwargs={"item": item})
        self.logger.info("Eventino list: %d items, %d Cluj candidates", len(items), candidates)
        if not candidates:
            self.logger.error("Eventino list has no Cluj candidates (%d items)", len(items))

    def parse_event(self, response, item):
        event = {**item, **(page_props(response).get("event") or {})}
        url = event_url(event)
        if event.get("is_cancelled"):
            self.skip("cancelled", url)
            return
        tba = bool(event.get("time_is_tba"))
        if tba:
            self._inc_stat("events/time_tba")

        coordinates = event.get("coordinates") or {}
        lat, lng = coordinates.get("lat"), coordinates.get("long")
        address = _address(event.get("address"))
        result = self.make_event(
            external_id=str(event["id"]),
            source_url=url,
            title=event["title"],
            description=event.get("description"),
            start_at=_when(event.get("start_date"), event.get("start_time"), tba),
            end_at=_when(event.get("end_date"), event.get("end_time"), tba),
            venue={
                "name": _venue_name(address, event.get("region")),
                "address": address,
                "city": event.get("region"),
                "lat": lat if lat and lng else None,
                "lng": lng if lat and lng else None,
            },
            price_text=_price_text(event.get("ticket_types"), event.get("currency")),
            source_category=_category(event.get("categories")),
            image_url=_image(event),
        )
        if result is not None:
            yield result
