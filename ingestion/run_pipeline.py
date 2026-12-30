"""Run extract + load from the command line.

Examples:
    python -m ingestion.run_pipeline                      # last 2 days (normal hourly run)
    python -m ingestion.run_pipeline --days-back 7
    python -m ingestion.run_pipeline --start 2024-01-01 --end 2024-12-31   # backfill
"""

from __future__ import annotations

import argparse
import logging
from datetime import date, timedelta

from ingestion.config import DATASETS, GCS_BUCKET, load_cities
from ingestion.extract import extract_dataset, make_session, write_raw_parquet
from ingestion.load import load, upload_to_gcs

log = logging.getLogger("pipeline")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Thai air quality extract + load")
    parser.add_argument("--start", type=date.fromisoformat, help="YYYY-MM-DD")
    parser.add_argument("--end", type=date.fromisoformat, help="YYYY-MM-DD (default: today)")
    parser.add_argument("--days-back", type=int, default=2, help="used when --start is not given")
    parser.add_argument(
        "--datasets", nargs="+", default=list(DATASETS), choices=list(DATASETS)
    )
    parser.add_argument("--cities", nargs="+", help="only these city_ids (default: all)")
    parser.add_argument("--skip-load", action="store_true", help="extract to Parquet only")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()

    end = args.end or date.today()
    start = args.start or end - timedelta(days=args.days_back)

    cities = load_cities()
    if args.cities:
        cities = [c for c in cities if c.city_id in set(args.cities)]
    log.info("Running %s for %s cities, %s -> %s", args.datasets, len(cities), start, end)

    session = make_session()
    for dataset in args.datasets:
        df = extract_dataset(dataset, cities, start, end, session=session)
        path = write_raw_parquet(df, dataset, start, end)
        log.info("Wrote %s rows to %s", len(df), path)
        if GCS_BUCKET:
            upload_to_gcs(path)
        if not args.skip_load:
            load(df, dataset)

    log.info("Done.")


if __name__ == "__main__":
    main()
