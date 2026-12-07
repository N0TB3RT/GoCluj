"""Add category slug and sort_order; add the Concert category.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-07
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# (name, slug) in display order; sort_order is the 1-based position.
CATEGORIES = [
    ("Party", "party"),
    ("Festival", "festival"),
    ("Târg / Expoziție", "targ-expozitie"),
    ("Tech & Meetups", "tech-meetups"),
    ("Eveniment Local", "eveniment-local"),
    ("Concert", "concert"),
    ("Cultură", "cultura"),
    ("Sport", "sport"),
    ("Altele", "altele"),
]
NEW_CATEGORY = "Concert"


def upgrade() -> None:
    op.add_column("categories", sa.Column("slug", sa.String(50), nullable=True))
    op.add_column("categories", sa.Column("sort_order", sa.SmallInteger(), nullable=True))

    categories = sa.table(
        "categories",
        sa.column("name", sa.String),
        sa.column("slug", sa.String),
        sa.column("sort_order", sa.SmallInteger),
    )
    for position, (name, slug) in enumerate(CATEGORIES, start=1):
        if name == NEW_CATEGORY:
            op.bulk_insert(categories, [{"name": name, "slug": slug, "sort_order": position}])
        else:
            op.execute(
                categories.update()
                .where(categories.c.name == name)
                .values(slug=slug, sort_order=position)
            )

    # Any non-official row (e.g. left over from local testing) still needs a value
    # before NOT NULL; it sorts after the official categories and stays hidden by the API.
    op.execute(
        "UPDATE categories SET slug = 'legacy-' || id, sort_order = 100 + id WHERE slug IS NULL"
    )

    op.alter_column("categories", "slug", nullable=False)
    op.alter_column("categories", "sort_order", nullable=False)
    op.create_unique_constraint("uq_categories_slug", "categories", ["slug"])


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM event_categories WHERE category_id IN "
            "(SELECT id FROM categories WHERE name = :name)"
        ).bindparams(name=NEW_CATEGORY)
    )
    op.execute(sa.text("DELETE FROM categories WHERE name = :name").bindparams(name=NEW_CATEGORY))
    op.drop_constraint("uq_categories_slug", "categories", type_="unique")
    op.drop_column("categories", "sort_order")
    op.drop_column("categories", "slug")
