# StarTickets spider

| | |
|---|---|
| Source | StarTickets, https://www.startickets.ro |
| Spider | `startickets` (`scrape/gocluj_scraper/spiders/startickets.py`) |
| Status | Implemented (SCRUM-51); live run 2026-12-09: 28 events (+1 cancelled skipped), 31 requests, ~40 s |
| Site checked | 2026-12-09 |
| Shared material | Model rules, counters, checklist: [../scraper-design.md](../scraper-design.md) |

> INV-01 (SCRUM-50): robots.txt disallows only `/customer/` and `/admin/`. The terms page (`/ro/pagina/terms-and-conditions`) renders without any text, so no stated restriction was found. Recorded in IMPLEMENTATION_PLAN §9.

## 1. Site facts

| Topic | Fact |
|---|---|
| Stack | Server-rendered PHP pages with schema.org JSON-LD (like iaBilet). |
| Listing | `https://www.startickets.ro/ro/evenimente/cluj-napoca`, then `/pagina/2`, ... 24 events per page; 2 pages (29 events) on 2026-12-09. The URL already filters by city. An `ItemList` JSON-LD gives each event's URL and name. The next page is `a.page-link[rel=next]`; a page past the end redirects (301). |
| Event URL | `/ro/bilete/<id>/<slug>`; `<id>` is the stable numeric id (also the JSON-LD `identifier`). |
| Detail JSON-LD | `@type` `MusicEvent` / `TheaterEvent` / `Event`, `name`, `url`, `startDate` and `endDate` with offset, `eventStatus`, `location{name, address{streetAddress, addressLocality}, geo}`, one `offers[]` entry per ticket category (`price`, `priceCurrency`), `image`. |
| Description | The JSON-LD `description` is cut at 300 characters ("…"). The full HTML text is in `div.epgreleasetext`. |
| Cancelled | A cancelled event keeps `EventScheduled`; only its title (`... - ANULAT`) and slug (`...-anulat`) show it. |
| Titles | End with the city and sometimes the time: `REGAL VIENEZ ... - Cluj Napoca - ora 20:00`. Two showings of one show differ only in that suffix and in id and time. |
| Images | `image_proxy.php?img=...&v=...` URLs, the same for JSON-LD `image` and `og:image`. |

## 2. Request flow

```
start_urls: /ro/evenimente/cluj-napoca
   │ parse(page): ItemList entries (0 on page 1 ─► ERROR)
   ├─ no /bilete/<id>/ in URL ─► skip("invalid_card") + ERROR
   ├─ id seen ─► ignore
   ├─ "anulat" in name or URL ─► skip("cancelled")
   ├─ follow detail ─► parse_event(external_id)
   │                    ├─ no Event JSON-LD ─► skip("no_jsonld") + WARNING
   │                    ├─ EventCancelled or "anulat" ─► skip("cancelled")
   │                    ├─ venue city not Cluj ─► skip("not_cluj")
   │                    └─ make_event (past ─► skip("past"))
   └─ a.page-link[rel=next] ─► next_page(page + 1) (respects max_pages)
```

## 3. Field mapping

| Event field | From |
|---|---|
| `external_id` | id from the listing URL (fallback: detail URL, then JSON-LD `identifier`) |
| `source_url` | JSON-LD `url` (canonicalized) |
| `title` | JSON-LD `name` without the trailing `- Cluj Napoca [- ora HH:MM]` |
| `description` | `div.epgreleasetext` HTML (tags stripped by the model); fallback JSON-LD `description` |
| `start_at`, `end_at`, `venue`, `price_text`, `image_url` | `jsonld_to_fields` (offers → "min - max RON") |
| `source_category` | JSON-LD `@type` unless it is the generic `Event` (mapped in `categories.toml`) |
| `image_url_large` | `og:image` |

## 4. Tests

`scrape/tests/test_startickets.py` with fixtures in `scrape/tests/fixtures/startickets/` (the two listing pages and two detail pages, one of them cancelled, all trimmed). Tests move the dates into the future.
