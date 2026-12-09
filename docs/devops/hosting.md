# INV-02 — Hosting investigation

**Date:** 2026-12-02 · **Status:** decided (account creation pending — manual steps below)

Goal: a free host for a student project, running the existing docker compose
stack (Postgres + FastAPI + static frontend + on-demand Scrapy), with automatic
HTTPS and deploys from `main`.

## Options compared

| Option | Cost | Effort | Postgres | Cron/scheduling | Verdict |
|---|---|---|---|---|---|
| **Azure for Students** (VM) | $100 credit / 12 mo, **no card** | Low — same compose stack | Full Postgres in compose | cron / compose run on the VM | **Chosen** |
| **Oracle Cloud Always Free** (VM) | $0 forever | Low — same compose stack | Full Postgres in compose | Same | Best $0 fallback; capacity lottery + card required at signup |
| GitHub Student Pack → Heroku | $13/mo credit × 24 mo | High — no compose; separate web/worker apps + Postgres add-on | Heroku Postgres (paid add-on, covered by credit) | Heroku Scheduler add-on | Rejected: re-architecture not worth it |
| Render free tier | $0 | Medium — no Docker compose; `render.yaml` | **Free Postgres expires after 30 days**; web services spin down after 15 min idle, 750 h/mo cap | Cron jobs limited | Rejected: DB would die mid-project |
| Railway / Fly.io | Trial credit only / pay-as-you-go | Medium | Possible but paid | Possible | Rejected: no real free tier |

Free Postgres is the blocker for every PaaS: Render's expires after 30 days,
Railway/Fly.io/Koyeb don't offer a persistent free database. A small VM keeps
the whole compose stack — including the daily scraper and future backups —
unchanged.

## Decision

- **Host:** Azure for Students credit → **Ubuntu 24.04 VM** (B2s preferred,
  B1s + 2 GB swap acceptable). $100 covers ~12 months of a B1s — well beyond
  the January 2027 ship date. Fallback if credits run out: **Oracle Cloud
  Always Free** A1.Flex (2 OCPU / 12 GB ARM) — genuinely free forever, but
  expect "out of capacity" retries and it requires a credit card at signup.
- **Domain:** GitHub Student Pack → **Namecheap free .me domain** (1 year,
  renews ~$15/yr — fine for a student project). Use `staging.<domain>` for
  staging now; `gocluj.<domain>` (or the bare domain) for production later.
  $0 fallback: a **DuckDNS** subdomain (`*.duckdns.org`) — works with Caddy's
  HTTP-01 challenge, no cost, less pretty.
- **Edge:** Caddy in the frontend image (`frontend/Caddyfile`) — automatic
  HTTPS, reverse-proxies `/api` to the backend, serves the static SPA.
- **DB & pgAdmin:** internal to the compose network only; never published.

## Manual steps still required (cannot be automated)

1. Verify as a student at https://education.github.com/pack and claim the
   **Azure $100 credit** and the **Namecheap .me domain**.
2. Create the Azure VM (see `vps-setup.md` §1) and note its public IP.
3. DNS: A record `staging.<domain>` → VM IP (before first deploy).
4. Add GitHub Actions secrets `VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY`
   (see `vps-setup.md` §8).
5. Merge to `main` → the Deploy workflow takes it from there.
