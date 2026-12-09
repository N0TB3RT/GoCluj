# I Like Cluj spider

| | |
|---|---|
| Source | I Like Cluj, https://ilikecluj.ro (Cluj event agenda / blog) |
| Spider | `ilikecluj` (`scrape/gocluj_scraper/spiders/ilikecluj.py`) |
| Status | Implemented (SCRUM-51); live run 2026-12-09: 18 events, 20 requests, ~25 s |
| Site checked | 2026-12-09 |
| Shared material | Model rules, counters, checklist: [../scraper-design.md](../scraper-design.md) |

> INV-01 (SCRUM-50): robots.txt disallows only `/imunify-bot-check`. The site publishes no terms of use. It replaces eventim.ro, which blocks automated clients (see IMPLEMENTATION_PLAN §9).

## 1. Site facts

| Topic | Fact |
|---|---|
| Stack | WordPress + EventON (lite) plugin. Events are the custom post type `ajde_events`, at `/events/<slug>/`. |
| Calendar | `/calendar-evenimente/` is server-rendered. It lists the events of the next 12 months (the shortcode has `number_of_months: 12`), one `div.eventon_list_event` per event and month, with `data-event_id` (post id) and `data-time` (UTC epoch start-end). Ongoing events are listed with a `past_event` class. An event spanning several months is listed once per month. |
| REST API | Public. `/wp-json/wp/v2/ajde_events?include=<ids>&_fields=id,link,event_type` gives the page link and category ids; `/wp-json/wp/v2/event_type` gives category names (Cultura, Timp Liber, Activitati copii, Festivaluri, Conferinte, Sport). Event dates are **not** in the REST data. |
| Detail | Event JSON-LD: `@id` (`event_<post id>_<repeat>`), `name`, `url`, `startDate`, `endDate`, `image`, HTML `description`, `location[]{name, address.streetAddress}` (missing on some events), `eventStatus`. No offers or prices. `og:image` is the same picture. |
| Dates | EventON writes `2026-12-9T19:00+2:00`: unpadded, with a fixed offset. |
| Volume | 18 events on 2026-12-09. The post archive holds about 1200 events back to 2019, so the REST list alone is not a usable listing (a 180-day "modified" window gave 163 past events out of 167). |
| Server | Slow under load (about 5 s per page when crawling many pages); the calendar flow keeps a run to about 20 requests. |

## 2. Request flow

```
start ─► GET /wp-json/wp/v2/event_type ─► parse_types (id → name)
           └─► GET /calendar-evenimente/ ─► parse: unique data-event_id (0 → ERROR)
                 └─► GET /wp-json/wp/v2/ajde_events?include=<≤100 ids> ─► parse_posts
                       └─► GET each link ─► parse_event
                             ├─ no Event JSON-LD ─► skip("no_jsonld") + WARNING
                             ├─ EventCancelled ─► skip("cancelled")
                             └─ make_event (past ─► skip("past"))
```

## 3. Field mapping

| Event field | From |
|---|---|
| `external_id` | JSON-LD `@id` without `event_` (e.g. `39587_0`); falls back to the post id |
| `source_url` | JSON-LD `url` (canonicalized) |
| `title`, `description`, `image_url` | `jsonld_to_fields` (HTML stripped by the model) |
| `start_at`, `end_at` | `fix_date()`: zero-pad and drop the offset, so the time is read as Europe/Bucharest (correct across DST whatever the site's offset setting is) |
| `venue` | `location[0]` name + street; `city` defaults to Cluj-Napoca when a place is given without a locality. No place → empty venue |
| `source_category` | first `event_type` name (Timp Liber is deliberately unmapped in `categories.toml`) |
| `image_url_large` | `og:image` |
| `price_text` | not available |

## 4. Known limits

- County events (e.g. Florești) are included: the site does not give a locality, so they cannot be told apart reliably (see scraper-design O2).
- Some events are also on ticketing sources (e.g. Regal Vienez and Carmina Burana are on StarTickets). Upserts are per source, so they appear once per source (cross-source dedup is a follow-up).
- Settings: `CONCURRENT_REQUESTS_PER_DOMAIN = 1` (small shared host), otherwise the project defaults.

## 5. Tests

`scrape/tests/test_ilikecluj.py` with fixtures in `scrape/tests/fixtures/ilikecluj/` (trimmed calendar, REST lists, two real detail pages). Tests move the dates into the future.
