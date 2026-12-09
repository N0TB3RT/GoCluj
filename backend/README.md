# GoCluj backend

FastAPI + SQLAlchemy 2 + Alembic on PostgreSQL. Interactive docs: `http://localhost:8000/docs`.

## Layout

```
backend/
  app/
    main.py            FastAPI app, CORS, router registration
    db.py              engine, session, Base, get_db
    core/config.py     Settings (pydantic-settings)
    models/            SQLAlchemy ORM: User, Category, Event, Favorite, event_categories
    schemas/           Pydantic v2 request/response models
    routers/           events.py, categories.py, ingest.py
    services/ingest.py upsert logic
  alembic/             migrations (the only source of the DB schema)
  tests/               pytest suite (+ fixtures/livetickets_sample.jsonl)
```

## Environment variables

| Variable | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | required | SQLAlchemy URL. A bare `postgresql://` is rewritten to `postgresql+psycopg2://`. |
| `INGEST_TOKEN` | empty | Shared secret for `POST /api/ingest/events`. Empty disables ingest (always 401). |
| `CORS_ORIGINS` | `http://localhost:3000` | Comma-separated allowed origins. |

The scraper uses the same `INGEST_TOKEN`, plus `INGEST_URL=http://backend:8000/api/ingest/events`.

## Migrations

The backend container runs `alembic upgrade head` on start. Manually:

```
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend alembic revision --autogenerate -m "message"
```

The first migration creates the schema and seeds 8 categories; `0004` adds `categories.slug` and
`categories.sort_order` and the Concert category (9 in total). It cannot be applied on top of a
database created by the old `data/schema1.sql`; use a fresh volume.

## Tests and lint

```
docker compose run --rm --no-deps backend pytest -q
docker compose run --rm --no-deps backend ruff check .
```

Tests use a separate database `<POSTGRES_DB>_test` on the same server. It is created if missing,
migrated with Alembic once per session, and `events`/`event_categories` are truncated between tests.

Dependencies: `requirements.txt` (runtime) and `requirements-dev.txt` (pytest, httpx, ruff), both pinned.

## Ingest endpoint

`POST /api/ingest/events` with header `X-Ingest-Token: <INGEST_TOKEN>` and body
`{"events": [...]}` (at most 500 events, unknown fields rejected with 422). Events are upserted by
`(source_name, external_id)`; category names in `categories` replace the event's links (unknown
names are ignored). Missing/wrong token or unset server token gives 401.

```json
{"received": 50, "created": 12, "updated": 38}
```

## Events API

- `GET /api/events?limit=20&offset=0` (limit 1..100, offset >= 0): upcoming events only
  (`coalesce(end_at, start_at) >= now()`), ordered by `start_at, id`.
- Optional filters combine with AND; matching categories within a repeated `category` parameter
  combine with OR. `category` values are the official category slugs listed below; an unknown slug
  (including a display name such as `Party`) returns 422.
- `when=today` selects events overlapping today's calendar day in `Europe/Bucharest`.
- `when=weekend` selects events overlapping the Saturday–Sunday interval containing today when
  today is Saturday/Sunday, or the next Saturday–Sunday interval otherwise.
- `date_from` and `date_to` accept inclusive ISO dates (`YYYY-MM-DD`) in `Europe/Bucharest`.
  An event matches when its interval overlaps the requested date range. `when` cannot be
  combined with `date_from`/`date_to` (422); reversed date ranges and invalid `when` values also
  return 422.
- `free=true|false` filters `is_free` exactly; events whose `is_free` is null match neither value.
- Filters are applied before pagination, so `total` is the count after all filters.
- Unknown query parameters are rejected with 422 (`extra_forbidden`, naming the parameter), so a
  typo or a retired parameter such as `today=true` fails loudly instead of being ignored.
- Example: `GET /api/events?category=party&category=festival&when=weekend&free=true&limit=10&offset=0`.
- `GET /api/events/{id}`: one event (past events included), or 404 `{"detail": "Event not found"}`.
- `GET /api/categories`: the nine official categories as `{id, slug, name}`, ordered by `sort_order`
  (Altele last) and returned even when no upcoming event uses them. Noncanonical category rows are not exposed.

The filters and total-count query execute in PostgreSQL. A performance test seeds 5,000 upcoming
events, exercises a combined category/date/free query, and asserts the median of three warmed
requests is below 300 ms. Run it with
`docker compose run --rm --no-deps backend pytest -q -s tests/test_events_performance.py`.
The latest local Docker/PostgreSQL 15 run measured a 7.2 ms median endpoint response; the
corresponding count query took 2.6 ms in `EXPLAIN ANALYZE`. These local measurements are not a
production SLA and should be repeated against deployment-scale data.

The event response and ingest models are Pydantic schemas exposed in `/docs`. Source and image
URLs must use HTTP(S), timestamps must include an offset, coordinates must be within valid
latitude/longitude ranges, and `end_at` cannot precede `start_at`. Optional fields retain their
existing nullability. Ingest and event responses use category display names; unknown ingest
category names are ignored.

Official categories (display name → slug, in display order):

`Party`→`party`, `Festival`→`festival`, `Târg / Expoziție`→`targ-expozitie`,
`Tech & Meetups`→`tech-meetups`, `Eveniment Local`→`eveniment-local`, `Concert`→`concert`,
`Cultură`→`cultura`, `Sport`→`sport`, `Altele`→`altele`.

```json
{
  "items": [
    {
      "id": 1,
      "source_name": "LiveTickets",
      "source_url": "https://www.livetickets.ro/bilete/balul-dintilor-de-lapte-1",
      "title": "Balul “Dinților de Lapte”",
      "description": null,
      "start_at": "2026-11-12T19:00:00Z",
      "end_at": "2026-11-13T03:00:00Z",
      "venue": {
        "name": "MATTER",
        "address": "Str. Universității 3",
        "city": "Cluj-Napoca",
        "lat": 46.7680736,
        "lng": 23.5902744
      },
      "price_text": "30 - 35 RON",
      "is_free": false,
      "categories": ["Party"],
      "source_category": "divertisment",
      "image_url": null,
      "image_url_large": null
    }
  ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

Datetimes are ISO 8601 with an offset (`Z` = UTC).

### Geographic filtering (`bbox`)

`GET /api/events` supports an optional `bbox` query parameter for filtering events within a geographic bounding box.

Format: `bbox=min_lng,min_lat,max_lng,max_lat`

Example:

`GET /api/events?bbox=23.55,46.75,23.63,46.80`

- Coordinates are expressed in decimal degrees (WGS84).
- Longitude must be between -180 and 180.
- Latitude must be between -90 and 90.
- All four coordinates must be finite numbers.
- Minimum bounds must not exceed maximum bounds.
- Bounding box boundaries are inclusive.
- Invalid bounding boxes return HTTP 422.
- Events with missing latitude or longitude are excluded when `bbox` is provided.
- Without `bbox`, events without coordinates remain visible in the regular feed.
- Geographic filtering can be combined with the other supported event filters using AND.
- Pagination and ordering remain unchanged.
- `total` represents the number of matching events before pagination.

The response retains the existing `venue` structure, including `name`, `address`, `city`, `lat` and `lng`.

Frontend clients using Leaflet should construct the bounding box in the following order: west, south, east, north.

The parameter is documented in the OpenAPI specification (`/docs`).

### Geocoding (DATA-04)

A separate enrichment job fills missing event coordinates from venue names/addresses.

The scraper triggers it automatically after a successful ingest via `POST /api/ingest/geocode` (header `X-Ingest-Token`). The endpoint returns `202` with `{"status": "started"}` and runs the job in the background, or `{"status": "already_running"}` if a run is in progress (one run at a time keeps the Nominatim limit global). A failed trigger only logs a warning in the scraper.

The CLI remains for manual runs:

`docker compose run --rm backend python -m app.geocode [--limit N] [--dry-run]`

- Only events with missing `lat`/`lng` are filled; source-provided coordinates (e.g. LiveTickets) are never overwritten.
- At the end it prints coordinate coverage of upcoming events.
- Lookup order: manual coordinates → `venue_geocodes` cache → Nominatim (OSM).
- Nominatim queries are bounded to the Cluj bbox (`23.45,46.70,23.75,46.83`, `bounded=1`).
- Queries are cleaned (`nr.`, postcodes, floors removed) and retried without diacritics; results that are only a city, district or boundary (centroids) are rejected.
- `POST /api/ingest/events` fills missing coordinates from the cache only (no network), so re-ingesting does not wipe geocoded coordinates.

Usage policy / rate limit:

- At most 1 request per second to Nominatim.
- Requests send an identifying User-Agent (`NOMINATIM_USER_AGENT`; the endpoint is configurable with `NOMINATIM_URL`).
- Results are cached in `venue_geocodes`, keyed by normalized `venue name|city` (accent- and case-insensitive; the address is used when there is no name), so each venue is looked up once.

Manual overrides:

- Coordinates for the top Cluj venues live in `app/services/geocoding/manual_venues.py` as `ManualVenue(name, lat, lng, aliases=())` entries and always win over the cache and Nominatim.
- To add a venue, append an entry with a comment naming the coordinate source (OSM element id or Nominatim lookup date). `aliases` lists alternative spellings used by event sources; matching uses the same normalization as the cache (case, diacritics and punctuation are ignored), so only wording differences need an alias.
- The job seeds these entries into `venue_geocodes` (source `manual`) on every run, replacing any earlier Nominatim result or negative entry for the same key.

Retrying a "not found":

- A cache row with NULL coordinates is a negative entry and is not queried again. To retry, delete the row from `venue_geocodes` and rerun the job.
