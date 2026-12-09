from enum import StrEnum

from pydantic import BaseModel, ConfigDict

# Single source of truth for the official catalog: (display name, slug) in display order.
# Keep in sync with the categories table (alembic migration 0004 sets slug and sort_order).
CATEGORIES: tuple[tuple[str, str], ...] = (
    ("Party", "party"),
    ("Festival", "festival"),
    ("Târg / Expoziție", "targ-expozitie"),
    ("Tech & Meetups", "tech-meetups"),
    ("Eveniment Local", "eveniment-local"),
    ("Concert", "concert"),
    ("Cultură", "cultura"),
    ("Sport", "sport"),
    ("Altele", "altele"),
)


def _member_key(slug: str) -> str:
    return slug.upper().replace("-", "_")


# Functional StrEnums keep display names and slugs aligned by construction.
CategoryName = StrEnum(
    "CategoryName",
    [(_member_key(slug), name) for name, slug in CATEGORIES],
    module=__name__,
)
CategorySlug = StrEnum(
    "CategorySlug",
    [(_member_key(slug), slug) for _, slug in CATEGORIES],
    module=__name__,
)

CATEGORY_NAMES = tuple(category.value for category in CategoryName)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: CategorySlug
    name: CategoryName
