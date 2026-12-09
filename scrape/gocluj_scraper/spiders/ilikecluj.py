"""Spider for I Like Cluj (https://ilikecluj.ro) - a Cluj-only event agenda.

The site is WordPress with the EventON plugin. Flow:

1. ``start``: GET ``/wp-json/wp/v2/event_type`` (id -> label, e.g. "Cultura").
2. ``parse``: GET the calendar page ``/calendar-evenimente/``. It is server-rendered and
   lists the events of the next 12 months as ``div.eventon_list_event[data-event_id]``
   (an ongoing event is listed too). One request gives every current event id.
3. ``parse_posts``: GET ``/wp-json/wp/v2/ajde_events?include=<ids>`` for each event's
   page link and category ids (at most 100 ids per request).
4. ``parse_event``: map the event page's Event JSON-LD. ``make_event`` drops past events.

EventON writes unpadded dates with a fixed offset (``2026-12-9T19:00+2:00``). The
offset is dropped and the time is read as Europe/Bucharest wall-clock time, so dates
stay right across DST whatever the site's offset setting is.
"""

import re

import scrapy

from gocluj_scraper.parsing.jsonld import extract_jsonld_events, jsonld_to_fields
from gocluj_scraper.parsing.text import canonical_url
from gocluj_scraper.spiders.base import BaseEventSpider

API = "https://ilikecluj.ro/wp-json/wp/v2/"
CALENDAR_URL = "https://ilikecluj.ro/calendar-evenimente/"
CITY = "Cluj-Napoca"
REST_BATCH = 100  # WordPress REST maximum per_page
_EVENTON_DATE_RE = re.compile(
    r"(\d{4})-(\d{1,2})-(\d{1,2})(?:T(\d{1,2}):(\d{2})(?::(\d{2}))?)?(?:Z|[+-]\d{1,2}:?\d{2})?"
)
_EVENT_ID_RE = re.compile(r"event_(\d+(?:_\d+)?)")


def fix_date(value):
    """Zero-pad an EventON date and drop its offset; leave anything else unchanged."""
    if not isinstance(value, str) or not (m := _EVENTON_DATE_RE.fullmatch(value.strip())):
        return value
    year, month, day, hour, minute, second = m.groups()
    text = f"{year}-{int(month):02d}-{int(day):02d}"
    if hour is not None:
        text += f"T{int(hour):02d}:{minute}:{second or '00'}"
    return text


def posts_url(ids: list[str]) -> str:
    return (
        f"{API}ajde_events?include={','.join(ids)}&per_page={REST_BATCH}"
        "&_fields=id,link,event_type"
    )


class IlikeclujSpider(BaseEventSpider):
    name = "ilikecluj"
    source_name = "I Like Cluj"
    allowed_domains = ["ilikecluj.ro"]
    # Small shared WordPress host: one request at a time.
    custom_settings = {"CONCURRENT_REQUESTS_PER_DOMAIN": 1}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.event_types: dict[int, str] = {}

    async def start(self):
        yield scrapy.Request(f"{API}event_type?per_page=100&_fields=id,name", self.parse_types)

    def parse_types(self, response):
        self.event_types = {t["id"]: t["name"] for t in response.json()}
        yield scrapy.Request(CALENDAR_URL, self.parse)

    def parse(self, response):
        """Collect the unique event ids of the calendar, in calendar order."""
        ids = list(
            dict.fromkeys(response.css("div.eventon_list_event::attr(data-event_id)").getall())
        )
        self.logger.info("I Like Cluj calendar: %d events", len(ids))
        if not ids:
            self.logger.error("I Like Cluj calendar has no events: %s", response.url)
            return
        for start in range(0, len(ids), REST_BATCH):
            yield scrapy.Request(posts_url(ids[start : start + REST_BATCH]), self.parse_posts)

    def parse_posts(self, response):
        for post in response.json():
            types = [self.event_types.get(t) for t in post.get("event_type") or []]
            yield response.follow(
                post["link"],
                self.parse_event,
                cb_kwargs={"post_id": post["id"], "category": next((t for t in types if t), None)},
            )

    def parse_event(self, response, post_id=None, category=None):
        events = extract_jsonld_events(response)
        if not events:
            self.skip("no_jsonld", response.url)
            self.logger.warning("I Like Cluj page has no Event JSON-LD: %s", response.url)
            return
        og_image = response.css('meta[property="og:image"]::attr(content)').get()
        for data in events:
            if (data.get("eventStatus") or "").endswith("EventCancelled"):
                self.skip("cancelled", response.url)
                continue
            data = {**data, "startDate": fix_date(data.get("startDate"))}
            data["endDate"] = fix_date(data.get("endDate"))
            fields = jsonld_to_fields(data)
            match = _EVENT_ID_RE.fullmatch(str(data.get("@id") or ""))
            fields["external_id"] = match.group(1) if match else str(post_id or "")
            fields["source_url"] = canonical_url(fields.get("source_url") or response.url)
            # The agenda is Cluj-only; a place without a locality is in Cluj-Napoca.
            if (venue := fields.get("venue")) and not venue.get("city"):
                venue["city"] = CITY
            fields["source_category"] = category
            fields["image_url_large"] = og_image
            item = self.make_event(**fields)
            if item is not None:
                yield item
