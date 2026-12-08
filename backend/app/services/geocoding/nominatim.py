"""Nominatim client used to geocode Cluj event venues."""

import re
import time
import unicodedata
from dataclasses import dataclass

import httpx

from app.core.config import settings

# (min_lng, min_lat, max_lng, max_lat): Cluj-Napoca plus Floresti and Apahida.
CLUJ_BBOX = (23.45, 46.70, 23.75, 46.83)

# Results describing a whole area (city, district, county...) are centroids, not venues.
AREA_ADDRESSTYPES = frozenset(
    {
        "city", "town", "village", "municipality", "county", "state", "state_district",
        "region", "country", "postcode", "city_district", "suburb", "borough", "quarter",
        "neighbourhood", "administrative",
    }
)  # fmt: skip

_NR = re.compile(r"\bnr\.?\s*(?=\d)", re.IGNORECASE)
_POSTCODE = re.compile(r"\b\d{6}\b,?")
_FLOOR = re.compile(r",?\s*etaj\s*\d+", re.IGNORECASE)
_LEADING_ZERO = re.compile(r"(?<=\s)0+(?=\d)")
_COUNTRY = re.compile(r",?\s*rom[aâ]nia\b", re.IGNORECASE)


def clean_address(text: str) -> str:
    """Drop noise Nominatim cannot parse: "nr.", postcodes, floors, country, stray commas."""
    cleaned = _NR.sub("", text)
    cleaned = _FLOOR.sub("", cleaned)
    cleaned = _POSTCODE.sub("", cleaned)
    cleaned = _COUNTRY.sub("", cleaned)
    cleaned = _LEADING_ZERO.sub("", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    parts = [p.strip() for p in cleaned.split(",")]
    return ", ".join(p for p in parts if p)


def strip_diacritics(text: str) -> str:
    """Nominatim often matches Romanian names only in one diacritic form, so try both."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def in_cluj(lat: float, lng: float) -> bool:
    min_lng, min_lat, max_lng, max_lat = CLUJ_BBOX
    return min_lat <= lat <= max_lat and min_lng <= lng <= max_lng


@dataclass(frozen=True)
class GeocodeResult:
    lat: float
    lng: float
    display_name: str | None
    query: str


class RateLimiter:
    """Blocks so that consecutive wait() calls are at least min_interval seconds apart."""

    def __init__(self, min_interval: float = 1.0, clock=time.monotonic, sleep=time.sleep):
        self.min_interval = min_interval
        self._clock = clock
        self._sleep = sleep
        self._last: float | None = None

    def wait(self) -> None:
        if self._last is not None:
            remaining = self.min_interval - (self._clock() - self._last)
            if remaining > 0:
                self._sleep(remaining)
        self._last = self._clock()


class NominatimClient:
    def __init__(
        self,
        client: httpx.Client | None = None,
        *,
        base_url: str = settings.nominatim_url,
        user_agent: str = settings.nominatim_user_agent,
        rate_limiter: RateLimiter | None = None,
        timeout: float = 10.0,
    ):
        self._owns_client = client is None
        self._client = client or httpx.Client(timeout=timeout)
        self._base_url = base_url
        self._user_agent = user_agent
        self._rate_limiter = rate_limiter or RateLimiter()
        self.requests_made = 0

    def __enter__(self) -> "NominatimClient":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def search(self, query: str) -> GeocodeResult | None:
        min_lng, min_lat, max_lng, max_lat = CLUJ_BBOX
        self._rate_limiter.wait()
        self.requests_made += 1
        response = self._client.get(
            self._base_url,
            params={
                "q": query,
                "format": "jsonv2",
                "limit": 1,
                "countrycodes": "ro",
                # Nominatim order: left,top,right,bottom
                "viewbox": f"{min_lng},{max_lat},{max_lng},{min_lat}",
                "bounded": 1,
            },
            headers={"User-Agent": self._user_agent},
        )
        response.raise_for_status()
        results = response.json()
        if not results:
            return None
        first = results[0]
        if first.get("addresstype") in AREA_ADDRESSTYPES or first.get("category") == "boundary":
            return None
        lat, lng = float(first["lat"]), float(first["lon"])
        if not in_cluj(lat, lng):
            return None
        return GeocodeResult(lat=lat, lng=lng, display_name=first.get("display_name"), query=query)

    def geocode_venue(
        self, name: str | None, address: str | None, city: str = "Cluj-Napoca"
    ) -> GeocodeResult | None:
        candidates: list[str] = []
        for parts in ((name, address, city), (address, city), (name, city)):
            if len([p for p in parts[:-1] if p and p.strip()]) == 0:
                continue
            base = clean_address(", ".join(p.strip() for p in parts if p and p.strip()))
            for query in (base, strip_diacritics(base)):
                if query and query not in candidates:
                    candidates.append(query)
        for query in candidates:
            result = self.search(query)
            if result is not None:
                return result
        return None
