import unicodedata

DEFAULT_CITY = "cluj napoca"


def normalize(text: str | None) -> str:
    """Strip diacritics, casefold and collapse non-alphanumeric runs to one space."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    chars = [c if c.isalnum() else " " for c in stripped.casefold()]
    return " ".join("".join(chars).split())


def venue_key(name: str | None, address: str | None, city: str | None) -> str | None:
    """Build the cache key, preferring the venue name over its address."""
    city_part = normalize(city) or DEFAULT_CITY
    for part in (normalize(name), normalize(address)):
        if part:
            return f"{part}|{city_part}"
    return None
