import os

from alembic.config import Config
from sqlalchemy import text

from alembic import command


def test_category_migration_round_trip(engine):
    config = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    config.attributes["url"] = engine.url.render_as_string(hide_password=False)
    try:
        command.downgrade(config, "0003")
        with engine.connect() as conn:
            names = conn.execute(text("SELECT name FROM categories")).scalars().all()
            columns = conn.execute(
                text(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_name = 'categories'"
                )
            ).scalars().all()
        assert "Concert" not in names
        assert {"slug", "sort_order"}.isdisjoint(columns)
    finally:
        command.upgrade(config, "head")

    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT name, slug, sort_order FROM categories ORDER BY sort_order")
        ).all()
    assert ("Concert", "concert", 6) in rows
    assert rows[-1] == ("Altele", "altele", 9)
