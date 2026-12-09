"""Spider for StarTickets (https://www.startickets.ro) - Cluj-Napoca events.

Server-rendered pages with schema.org JSON-LD, the same shape as iaBilet. Flow:

1. ``parse``: the Cluj listing ``/ro/evenimente/cluj-napoca`` (and ``/pagina/N``) has an
   ``ItemList`` JSON-LD with each event's URL and name. Cancelled events are skipped
   here; the rest are followed. The next page is the ``a.page-link[rel=next]`` link.
2. ``parse_event``: map the detail page's Event JSON-LD (``MusicEvent``,
   ``TheaterEvent``, ...): dates with offset, venue with address and coordinates, and
   one offer per ticket category. The JSON-LD description is cut at 300 characters, so
   the full text comes from ``div.epgreleasetext``.

Cancelled events keep ``EventScheduled`` in their JSON-LD; only the title and URL say
"ANULAT", so both are checked.
"""

import re
from urllib.parse import urlsplit

from gocluj_scraper.parsing.jsonld import (
    extract_jsonld_events,
    extract_jsonld_nodes,
    jsonld_to_fields,
)
from gocluj_scraper.parsing.text import canonical_url, is_cluj, strip_accents
from gocluj_scraper.spiders.base import BaseEventSpider

_EVENT_ID_RE = re.compile(r"/bilete/(\d+)(?:/|$)")
_CANCELLED_RE = re.compile(r"\banulat[a]?\b")
# Titles end with the city and sometimes the show time ("... - Cluj Napoca - ora 20:00").
_TITLE_SUFFIX_RE = re.compile(
    r"\s*[-–]\s*cluj[\s-]*napoca(?:\s*[-–]\s*ora\s+\d{1,2}[:.]\d{2})?\s*$", re.IGNORECASE
)


def is_cancelled(*texts: str | None) -> bool:
    """True if a title or URL marks the event as cancelled ("ANULAT")."""
    folded = strip_accents(" ".join(t for t in texts if t)).lower()
    return bool(_CANCELLED_RE.search(folded))


def clean_title(title: str) -> str:
    return _TITLE_SUFFIX_RE.sub("", title).strip() or title


def _event_id(url: str | None) -> str | None:
    match = _EVENT_ID_RE.search(urlsplit(url or "").path)
    return match.group(1) if match else None


def _source_category(data: dict) -> str | None:
    """The schema.org type (e.g. "TheaterEvent"); the generic "Event" says nothing."""
    types = data.get("@type")
    types = [types] if isinstance(types, str) else types or []
    return next((t for t in types if isinstance(t, str) and t != "Event"), None)


class StarticketsSpider(BaseEventSpider):
    name = "startickets"
    source_name = "StarTickets"
    allowed_domains = ["startickets.ro"]
    start_urls = ["https://www.startickets.ro/ro/evenimente/cluj-napoca"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._seen: set[str] = set()

    def parse(self, response, page=1):
        entries = [
            entry
            for item_list in extract_jsonld_nodes(response, "ItemList")
            for entry in item_list.get("itemListElement") or []
            if isinstance(entry, dict)
        ]
        if not entries:
            if page == 1:
                self.logger.error("StarTickets listing has no events: %s", response.url)
            return

        for entry in entries:
            url = entry.get("url")
            external_id = _event_id(url)
            if external_id is None:
                self.skip("invalid_card", response.url)
                self.logger.error("StarTickets list item has no event id: %s", url)
                continue
            if external_id in self._seen:
                continue
            self._seen.add(external_id)
            url = canonical_url(response.urljoin(url))
            if is_cancelled(entry.get("name"), url):
                self.skip("cancelled", url)
                continue
            yield response.follow(url, self.parse_event, cb_kwargs={"external_id": external_id})

        href = response.css('a.page-link[rel="next"]::attr(href)').get()
        if href:
            request = self.next_page(response, href, page + 1)
            if request is not None:
                yield request

    def parse_event(self, response, external_id=None):
        events = extract_jsonld_events(response)
        if not events:
            self.skip("no_jsonld", response.url)
            self.logger.warning("StarTickets page has no Event JSON-LD: %s", response.url)
            return
        description = response.css("div.epgreleasetext").get()
        og_image = response.css('meta[property="og:image"]::attr(content)').get()
        for data in events:
            fields = jsonld_to_fields(data)
            url = canonical_url(fields.get("source_url") or response.url)
            if (data.get("eventStatus") or "").endswith("EventCancelled") or is_cancelled(
                fields.get("title"), url
            ):
                self.skip("cancelled", url)
                continue
            city = (fields.get("venue") or {}).get("city")
            if city and not is_cluj(city):
                self.skip("not_cluj", url)
                continue
            fields["external_id"] = (
                external_id or _event_id(url) or str(data.get("identifier") or "")
            )
            fields["source_url"] = url
            if title := fields.get("title"):
                fields["title"] = clean_title(title)
            if description:
                fields["description"] = description
            fields["source_category"] = _source_category(data)
            fields["image_url_large"] = og_image
            item = self.make_event(**fields)
            if item is not None:
                yield item
