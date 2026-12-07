"""CLI: fill missing event coordinates. Usage: python -m app.geocode [--limit N] [--dry-run]."""

import argparse
import logging

from app.db import SessionLocal
from app.services.geocoding.job import run_geocoding
from app.services.geocoding.nominatim import NominatimClient


def main() -> None:
    parser = argparse.ArgumentParser(description="Geocode upcoming events without coordinates.")
    parser.add_argument("--limit", type=int, default=None, help="max venues to geocode this run")
    parser.add_argument("--dry-run", action="store_true", help="make no requests and no writes")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    with SessionLocal() as db, NominatimClient() as client:
        report = run_geocoding(db, client, limit=args.limit, dry_run=args.dry_run)

    print(f"Venue keys:           {report.keys_total}")
    print(f"Skipped (no venue):   {report.skipped_no_key}")
    print(f"Cache hits:           {report.cache_hits}")
    print(f"Geocoded:             {report.geocoded}")
    print(f"Not found:            {report.not_found}")
    print(f"Errors:               {report.errors}")
    print(f"Events updated:       {report.events_updated}")
    print(f"Nominatim requests:   {report.requests_made}")
    print(
        f"Coverage:             {report.upcoming_with_coords}/{report.upcoming_total} "
        f"({report.coverage:.1%})"
    )


if __name__ == "__main__":
    main()
