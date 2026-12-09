"""Accuracy of the auto-tagger against the human-approved gold set."""

import json
from pathlib import Path

from gocluj_scraper.tagging import tag

GOLD_PATH = Path(__file__).parent / "fixtures" / "tagging_gold.jsonl"
THRESHOLD = 0.80


def _load_gold() -> list[dict]:
    lines = GOLD_PATH.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def _is_correct(returned: list[str], expected: list[str]) -> bool:
    """Correct iff at least one label is returned and every returned label is expected."""
    return bool(returned) and set(returned) <= set(expected)


def test_tagging_accuracy_on_gold_set():
    rows = _load_gold()
    assert len(rows) == 50

    misses = []
    for number, row in enumerate(rows, start=1):
        returned = tag(row["title"], row["description"], row["source_category"])
        if not _is_correct(returned, row["expected"]):
            misses.append(
                f"  line {number}: {row['title']!r} returned={returned} expected={row['expected']}"
            )

    accuracy = (len(rows) - len(misses)) / len(rows)
    report = "\n".join(misses)
    summary = f"accuracy {accuracy:.2f} < {THRESHOLD:.2f} ({len(misses)} misses of {len(rows)})"
    assert accuracy >= THRESHOLD, f"{summary}:\n{report}"
