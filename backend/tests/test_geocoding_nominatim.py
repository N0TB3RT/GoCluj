import httpx
import pytest

from app.services.geocoding.nominatim import (
    NominatimClient,
    RateLimiter,
    clean_address,
    in_cluj,
    strip_diacritics,
)


class FakeTime:
    def __init__(self):
        self.now = 100.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(handler, fake: FakeTime | None = None) -> NominatimClient:
    fake = fake or FakeTime()
    limiter = RateLimiter(1.0, clock=fake.clock, sleep=fake.sleep)
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return NominatimClient(http, base_url="https://nominatim.test/search", rate_limiter=limiter)


HIT = [{"lat": "46.7712", "lon": "23.6236", "display_name": "Somewhere, Cluj-Napoca"}]


def test_rate_limiter_spaces_quick_calls():
    fake = FakeTime()
    limiter = RateLimiter(1.0, clock=fake.clock, sleep=fake.sleep)
    for _ in range(3):
        limiter.wait()
    assert fake.sleeps == pytest.approx([1.0, 1.0])


def test_rate_limiter_does_not_sleep_after_enough_time():
    fake = FakeTime()
    limiter = RateLimiter(1.0, clock=fake.clock, sleep=fake.sleep)
    limiter.wait()
    fake.now += 5
    limiter.wait()
    assert fake.sleeps == []


def test_in_cluj_is_inclusive():
    assert in_cluj(46.70, 23.45)
    assert in_cluj(46.83, 23.75)
    assert not in_cluj(44.43, 26.10)


def test_search_sends_expected_request():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=HIT)

    client = make_client(handler)
    client.search("Casa Tiff, Cluj-Napoca")
    params = seen[0].url.params
    assert params["q"] == "Casa Tiff, Cluj-Napoca"
    assert params["format"] == "jsonv2"
    assert params["limit"] == "1"
    assert params["countrycodes"] == "ro"
    assert params["viewbox"] == "23.45,46.83,23.75,46.7"
    assert params["bounded"] == "1"
    assert "GoCluj" in seen[0].headers["User-Agent"]


def test_search_parses_in_bounds_result():
    client = make_client(lambda request: httpx.Response(200, json=HIT))
    result = client.search("x")
    assert result is not None
    assert (result.lat, result.lng) == (46.7712, 23.6236)
    assert result.display_name == "Somewhere, Cluj-Napoca"
    assert result.query == "x"


def test_search_out_of_bounds_returns_none():
    far = [{"lat": "44.4268", "lon": "26.1025", "display_name": "Bucharest"}]
    client = make_client(lambda request: httpx.Response(200, json=far))
    assert client.search("x") is None


def test_search_empty_list_returns_none():
    client = make_client(lambda request: httpx.Response(200, json=[]))
    assert client.search("x") is None


def test_geocode_venue_falls_back_to_next_query():
    queries = []

    def handler(request: httpx.Request) -> httpx.Response:
        queries.append(request.url.params["q"])
        return httpx.Response(200, json=[] if len(queries) == 1 else HIT)

    client = make_client(handler)
    result = client.geocode_venue("Casa Tiff", "Str. Memorandumului 1")
    assert result is not None
    assert queries == [
        "Casa Tiff, Str. Memorandumului 1, Cluj-Napoca",
        "Str. Memorandumului 1, Cluj-Napoca",
    ]
    assert client.requests_made == 2


def test_geocode_venue_skips_empty_parts_and_dedupes():
    queries = []

    def handler(request: httpx.Request) -> httpx.Response:
        queries.append(request.url.params["q"])
        return httpx.Response(200, json=[])

    client = make_client(handler)
    assert client.geocode_venue("Casa Tiff", None) is None
    assert queries == ["Casa Tiff, Cluj-Napoca"]


def test_http_error_propagates():
    client = make_client(lambda request: httpx.Response(500))
    with pytest.raises(httpx.HTTPStatusError):
        client.search("x")


@pytest.mark.parametrize("addresstype", ["city", "suburb", "administrative", "county"])
def test_search_rejects_area_level_results(addresstype):
    centroid = [{**HIT[0], "addresstype": addresstype, "category": "place"}]
    client = make_client(lambda request: httpx.Response(200, json=centroid))
    assert client.search("x") is None


def test_search_rejects_boundary_category():
    boundary = [{**HIT[0], "addresstype": "other", "category": "boundary"}]
    client = make_client(lambda request: httpx.Response(200, json=boundary))
    assert client.search("x") is None


def test_search_accepts_venue_and_street_results():
    for addresstype, category in (("amenity", "amenity"), ("road", "highway")):
        hit = [{**HIT[0], "addresstype": addresstype, "category": category}]
        client = make_client(lambda request, hit=hit: httpx.Response(200, json=hit))
        assert client.search("x") is not None


def test_geocode_venue_falls_back_past_area_result():
    queries = []

    def handler(request: httpx.Request) -> httpx.Response:
        queries.append(request.url.params["q"])
        if len(queries) == 1:
            return httpx.Response(200, json=[{**HIT[0], "addresstype": "city"}])
        return httpx.Response(200, json=HIT)

    client = make_client(handler)
    assert client.geocode_venue("Casa Tiff", "Str. Memorandumului 1") is not None
    assert len(queries) == 2


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Strada Republicii Nr. 110, Cluj-Napoca", "Strada Republicii 110, Cluj-Napoca"),
        ("str. Orăștiei nr.10, Cluj-Napoca", "str. Orăștiei 10, Cluj-Napoca"),
        ("Strada Bucium 2, Cluj-Napoca 400535", "Strada Bucium 2, Cluj-Napoca"),
        (
            "Strada Petőfi Sándor 4, 400611 Cluj-Napoca, România",
            "Strada Petőfi Sándor 4, Cluj-Napoca",
        ),
        ("Strada Horea 05, Cluj-Napoca", "Strada Horea 5, Cluj-Napoca"),
        ("Piata Unirii nr. 10, etaj 2 Cluj Napoca", "Piata Unirii 10 Cluj Napoca"),
        ("Strada Mihail Kogălniceanu 5,, Cluj-Napoca", "Strada Mihail Kogălniceanu 5, Cluj-Napoca"),
    ],
)
def test_clean_address(raw, expected):
    assert clean_address(raw) == expected


def test_strip_diacritics():
    assert strip_diacritics("Orăștiei Brătianu Petőfi Sándor") == "Orastiei Bratianu Petofi Sandor"


def test_geocode_venue_tries_ascii_variant_after_diacritic_query():
    queries = []

    def handler(request: httpx.Request) -> httpx.Response:
        queries.append(request.url.params["q"])
        return httpx.Response(200, json=[] if "ă" in request.url.params["q"] else HIT)

    client = make_client(handler)
    result = client.geocode_venue(None, "Str. Orăștiei nr. 10")
    assert result is not None
    assert queries == ["Str. Orăștiei 10, Cluj-Napoca", "Str. Orastiei 10, Cluj-Napoca"]
