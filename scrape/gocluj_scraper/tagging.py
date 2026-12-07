"""Rule-based auto-tagging of events into models.CATEGORIES (rules in categories.toml)."""

import re
import tomllib
from pathlib import Path

from gocluj_scraper.models import CATEGORIES
from gocluj_scraper.parsing.text import strip_accents

FALLBACK = "Altele"
_CONFIG_PATH = Path(__file__).with_name("categories.toml")


def _fold(text: str) -> str:
    return strip_accents(text).lower()


def _keyword_pattern(keyword: str) -> str:
    """Regex for one keyword: a trailing ``*`` is a prefix stem, spaces match any whitespace."""
    word = _fold(keyword).strip()
    stem = word.endswith("*")
    pattern = r"\s+".join(re.escape(part) for part in word.rstrip("*").split())
    return rf"\b{pattern}\w*" if stem else rf"\b{pattern}\b"


def _load_rules() -> dict[str, tuple[re.Pattern | None, set[str]]]:
    with _CONFIG_PATH.open("rb") as fh:
        config = tomllib.load(fh)["categories"]
    if list(config) != CATEGORIES:
        raise ValueError(
            f"{_CONFIG_PATH.name} categories {list(config)} must equal models.CATEGORIES "
            f"{CATEGORIES} (same names, same order)"
        )
    rules = {}
    for name, table in config.items():
        keywords = table.get("keywords", [])
        regex = re.compile("|".join(map(_keyword_pattern, keywords))) if keywords else None
        labels = {_fold(label).strip() for label in table.get("source_categories", [])}
        rules[name] = (regex, labels)
    return rules


_RULES = _load_rules()


def tag(title: str, description: str | None, source_category: str | None) -> list[str]:
    """All categories matched by title/description keywords or the source label.

    Returned in ``CATEGORIES`` order; ``["Altele"]`` when nothing matches.
    """
    text = _fold(f"{title}\n{description or ''}")
    label = _fold(source_category).strip() if source_category else None
    matched = [
        name
        for name, (regex, labels) in _RULES.items()
        if (label in labels) or (regex is not None and regex.search(text))
    ]
    return matched or [FALLBACK]
