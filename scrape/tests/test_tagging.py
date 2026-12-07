import tomllib

import pytest

from gocluj_scraper.models import CATEGORIES
from gocluj_scraper.tagging import _CONFIG_PATH, tag


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Petrecere de Revelion", "Party"),
        ("Friday club night with a DJ set", "Party"),
        ("Festivalul de vară", "Festival"),
        ("Summer music festival", "Festival"),
        ("Târg de Crăciun", "Târg / Expoziție"),
        ("Photography exhibition", "Târg / Expoziție"),
        ("Conferință de securitate", "Tech & Meetups"),
        ("Python meetup and tech talk", "Tech & Meetups"),
        ("Acțiune caritabilă în cartier", "Eveniment Local"),
        ("Community picnic for kids", "Eveniment Local"),
        ("Concert simfonic", "Concert"),
        ("Jazz band live", "Concert"),
        ("Piesă de teatru", "Cultură"),
        ("Stand-up comedy night", "Cultură"),
        ("Crosul de toamnă: alergare în parc", "Sport"),
        ("Football match", "Sport"),
    ],
)
def test_keyword_hits(title, expected):
    assert expected in tag(title, None, None)


@pytest.mark.parametrize("title", ["EXPOZIȚIE de pictură", "expozitie de pictura"])
def test_diacritics_and_case_insensitive(title):
    assert tag(title, None, None) == ["Târg / Expoziție"]


def test_whole_word_guards():
    assert "Sport" not in tag("Transport gratuit", None, None)
    assert "Târg / Expoziție" not in tag("party", None, "Party")


@pytest.mark.parametrize(
    ("description", "absent"),
    [
        ("Trupa vine din Târgu Mureș.", "Târg / Expoziție"),
        ("The play will run for two hours.", "Sport"),
        ("Biletele electronice se trimit pe email.", "Party"),
        ("Evenimentul va fi filmat.", "Cultură"),
        ("Includes a guided tour.", "Concert"),
    ],
)
def test_incidental_words_do_not_tag(description, absent):
    assert absent not in tag("Ceva", description, None)


def test_stem_matches_inflection():
    assert tag("Concertele lunii", None, None) == ["Concert"]


def test_phrase_matches_across_whitespace():
    assert "Party" in tag("Open\n  bar all night", None, None)


@pytest.mark.parametrize(
    ("label", "expected"),
    [
        ("Expo / Muzee", ["Târg / Expoziție"]),
        ("stand-up COMEDY", ["Cultură"]),
        ("Rock", ["Concert"]),
        ("Clasica si Balet", ["Cultură"]),
        ("art", ["Târg / Expoziție"]),
        ("Trending events", ["Altele"]),
        ("Evenimente recomandate", ["Altele"]),
    ],
)
def test_source_category_labels(label, expected):
    assert tag("Ceva", None, label) == expected


def test_generic_workshop_is_not_tech():
    assert tag("Atelier de paste pentru copii", None, "Workshop") == ["Eveniment Local"]
    assert "Tech & Meetups" in tag("Tech workshop: intro to Python", None, "Workshop")


def test_source_label_is_not_substring_matched():
    assert tag("Ceva", None, "Smart events") == ["Altele"]


def test_multi_label_in_categories_order():
    assert tag("Sport", "Festival cu concert și petrecere", None) == [
        "Party",
        "Festival",
        "Concert",
        "Sport",
    ]


@pytest.mark.parametrize(
    ("title", "description"), [("", None), ("Xyz", None), ("Ceva", "Nimic relevant aici")]
)
def test_fallback(title, description):
    assert tag(title, description, None) == ["Altele"]


def test_config_names_match_categories():
    with _CONFIG_PATH.open("rb") as fh:
        assert list(tomllib.load(fh)["categories"]) == CATEGORIES
    assert len(CATEGORIES) == 9
    assert CATEGORIES.index("Eveniment Local") + 1 == CATEGORIES.index("Concert")
    assert CATEGORIES.index("Concert") + 1 == CATEGORIES.index("Cultură")


def test_concert_vs_culture():
    rock = tag("Concert rock", None, None)
    assert "Concert" in rock and "Cultură" not in rock
    theatre = tag("Piesă de teatru", None, None)
    assert "Cultură" in theatre and "Concert" not in theatre
    assert tag("Party cu concert live", None, None) == ["Party", "Concert"]
    assert tag("Friday DJ set", None, None) == ["Party"]
    assert tag("Concert", None, "Clasica si Balet") == ["Concert", "Cultură"]
