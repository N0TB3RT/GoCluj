from sqlalchemy import inspect

from app.models import VenueGeocode
from app.services.geocoding.keys import normalize, venue_key


def test_normalize_strips_diacritics_and_case():
    assert normalize("Casa de Cultură a Studenților") == normalize("casa de cultura a studentilor")
    assert normalize("Școala Ț") == "scoala t"


def test_normalize_collapses_punctuation_and_whitespace():
    assert normalize("  Cluj-Napoca,  (Sala   Mare)! ") == "cluj napoca sala mare"


def test_normalize_empty_values():
    assert normalize(None) == ""
    assert normalize("") == ""
    assert normalize(" -- ") == ""


def test_venue_key_prefers_name():
    assert venue_key("Casa de Cultură", "Str. X 1", "Cluj-Napoca") == "casa de cultura|cluj napoca"


def test_venue_key_falls_back_to_address():
    key = venue_key("  ", "Str. Memorandumului 21", "Cluj-Napoca")
    assert key == "str memorandumului 21|cluj napoca"
    assert venue_key(None, "Str. Memorandumului 21", None) == "str memorandumului 21|cluj napoca"


def test_venue_key_none_when_name_and_address_missing():
    assert venue_key(None, None, "Cluj-Napoca") is None
    assert venue_key("", " ", None) is None


def test_venue_key_default_city_matches_explicit_city():
    assert venue_key("Form Space", None, None) == venue_key("Form Space", None, "Cluj-Napoca")
    assert venue_key("Form Space", None, "") == venue_key("Form Space", None, "cluj napoca")


def test_venue_key_other_city_differs():
    assert venue_key("Form Space", None, "Turda") == "form space|turda"


def test_migration_created_venue_geocodes_table(engine):
    columns = {c["name"] for c in inspect(engine).get_columns("venue_geocodes")}
    assert columns == {"key", "lat", "lng", "source", "query", "display_name", "updated_at"}


def test_not_found_row_with_null_coordinates(db_session):
    db_session.add(VenueGeocode(key="nowhere|cluj napoca", source="nominatim"))
    db_session.commit()
    row = db_session.get(VenueGeocode, "nowhere|cluj napoca")
    assert row.lat is None and row.lng is None
    assert row.updated_at is not None
