# Eventino spider

| | |
|---|---|
| Source | Eventino, https://www.eventino.co |
| Spider | `eventino` (`scrape/gocluj_scraper/spiders/eventino.py`) |
| Status | Implemented (SCRUM-51); live run 2026-12-09: 22 events, 23 requests, ~40 s |
| Site checked | 2026-12-09 |
| Shared material | Model rules, counters, checklist: [../scraper-design.md](../scraper-design.md) |

> INV-01 (SCRUM-50): robots.txt allows the pages used. The terms of use (§15) forbid copying platform content without written consent; this is recorded as a pending owner decision in IMPLEMENTATION_PLAN §9, the same accepted risk as LiveTickets.

## 1. Site facts

| Topic | Fact |
|---|---|
| robots.txt | Disallows `/api/`, account, checkout and ticket paths, `/search-results` and `?search_term=` / `?category_*=` / `?utm_` filters. City and event pages are allowed. We never call `/api/`. |
| Stack | Next.js (pages router). Every page embeds its data as JSON in `<script id="__NEXT_DATA__">` → `props.pageProps`. |
| Listing | `https://www.eventino.co/events/romania/cluj-napoca`. `pageProps.events.upcoming` holds every upcoming Cluj event (22 on 2026-12-09) in one page, with no pagination. `events.past` and `events.results` are not used. |
| Listing item | `id`, `slug`, `title`, `type`, `in_draft`, `start_date` / `start_time`, `end_date` / `end_time` (local wall clock), `time_is_tba`, `region` (city), `address`, `coordinates{lat,long}`, `event_location_type`, `ticket_types[]{price,is_active,is_archived}`, `currency`, `categories[]` (strings), `images[]`. |
| Detail | `/<slug>/<id>`. `pageProps.event` adds the full `description`, `is_cancelled`, `is_sold_out`, `event_images[]` and `categories[]{name,slug}`. Also has Event JSON-LD (UTC `startDate`), but it is not used. |
| Venue | No venue name field. `address` often repeats itself ("Strada X 8, Strada X 8"); repeats are removed. Organizers often type the place first ("Wonderland, Strada Dianei 72"), so the first part of the address becomes the venue name (the frontend shows only the name on cards and map popups). `region` is the nearest city: events in nearby villages (e.g. Feleacu) still say Cluj-Napoca. |

## 2. Request flow

```
start ─► GET /events/romania/cluj-napoca
          │ parse: for each events.upcoming item (deduplicated by id)
          ├─ in_draft or type != PUBLIC ─► skip("not_public")
          ├─ event_location_type != physical ─► skip("online")
          ├─ region not Cluj ─► skip("not_cluj")
          └─ GET /<slug>/<id> ─► parse_event(item)
                                   ├─ is_cancelled ─► skip("cancelled")
                                   └─ make_event (past ─► skip("past"))
```

A list with 0 candidates logs an ERROR, so the run summary flags it as failed.

## 3. Field mapping

| Event field | From (detail value overrides the list item) |
|---|---|
| `external_id` | `id` |
| `source_url` | `https://www.eventino.co/<slug>/<id>` |
| `title`, `description` | `title`, `description` |
| `start_at`, `end_at` | `start_date`+`start_time`, `end_date`+`end_time`, read as Europe/Bucharest. When `time_is_tba` is set, dates only (start 00:00, end 23:59:59) and `events/time_tba` is counted |
| `venue` | `name` = first part of the address (none when it is only the city), `address` (repeats removed), `city=region`, `lat`/`lng` from `coordinates` (both or none) |
| `price_text` | `format_price` over active, non-archived `ticket_types[].price` + `currency` ("0 RON" → free) |
| `source_category` | first `categories[]` name (mapped in `categories.toml`) |
| `image_url` | first `event_images[].image` by `order`, else `images[0]` |

## 4. Failure modes

| Symptom | Effect |
|---|---|
| No `__NEXT_DATA__` or a changed shape | `ValueError` / `KeyError` → the spider errors and the run is flagged as failed |
| 0 Cluj candidates | ERROR log → `failed: true` in the run summary, exit code 1 |

## 5. Tests

`scrape/tests/test_eventino.py` with fixtures in `scrape/tests/fixtures/eventino/` (the real `__NEXT_DATA__` of the city page, trimmed to 3 events, and of one detail page). Tests move the dates into the future.
