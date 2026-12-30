"""Extract hourly air quality and weather data from the free Open-Meteo APIs.

Docs:
- Air quality: https://open-meteo.com/en/docs/air-quality-api
- Weather:     https://open-meteo.com/en/docs (recent) and
               https://open-meteo.com/en/docs/historical-weather-api (history)
"""

from __future__ import annotations

import logging
import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from ingestion.config import DATASETS, RAW_DIR, TIMEZONE, City

log = logging.getLogger(__name__)

AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
WEATHER_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

# The forecast API also returns the last ~3 months; older weather comes from the archive.
FORECAST_LOOKBACK_DAYS = 85


def make_session() -> requests.Session:
    """HTTP session that retries on rate limits (429) and server errors."""
    retry = Retry(
        total=5,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def date_chunks(start: date, end: date, days: int = 31) -> list[tuple[date, date]]:
    """Split a date range into smaller ranges so each API call stays small."""
    if end < start:
        raise ValueError(f"end {end} is before start {start}")
    chunks = []
    current = start
    while current <= end:
        chunk_end = min(current + timedelta(days=days - 1), end)
        chunks.append((current, chunk_end))
        current = chunk_end + timedelta(days=1)
    return chunks


def endpoint_for(dataset: str, chunk_start: date, today: date) -> str:
    if dataset == "air_quality":
        return AIR_QUALITY_URL
    if chunk_start >= today - timedelta(days=FORECAST_LOOKBACK_DAYS):
        return WEATHER_FORECAST_URL
    return WEATHER_ARCHIVE_URL


def fetch_hourly(
    session: requests.Session,
    url: str,
    city: City,
    variables: list[str],
    start: date,
    end: date,
) -> dict:
    params = {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "hourly": ",".join(variables),
        "timezone": TIMEZONE,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
    }
    response = session.get(url, params=params, timeout=60)
    response.raise_for_status()
    return response.json()


def to_dataframe(
    payload: dict, city: City, variables: list[str], ingested_at: pd.Timestamp
) -> pd.DataFrame:
    """Turn the API's column-style JSON into one row per city per hour."""
    hourly = payload.get("hourly", {})
    df = pd.DataFrame({"observed_at": pd.to_datetime(hourly.get("time", []))})
    for var in variables:
        values = hourly.get(var)
        df[var] = pd.to_numeric(pd.Series(values), errors="coerce") if values else float("nan")
        df[var] = df[var].astype("float64")
    df.insert(0, "city_id", city.city_id)
    df["ingested_at"] = ingested_at
    return df


def extract_dataset(
    dataset: str,
    cities: list[City],
    start: date,
    end: date,
    session: requests.Session | None = None,
    pause_seconds: float = 0.2,
) -> pd.DataFrame:
    """Download one dataset for all cities between start and end (inclusive)."""
    variables = DATASETS[dataset]
    session = session or make_session()
    ingested_at = pd.Timestamp.now(tz="UTC")
    today = date.today()
    frames = []
    for city in cities:
        for chunk_start, chunk_end in date_chunks(start, end):
            url = endpoint_for(dataset, chunk_start, today)
            log.info("%s | %s | %s -> %s", dataset, city.city_id, chunk_start, chunk_end)
            payload = fetch_hourly(session, url, city, variables, chunk_start, chunk_end)
            frames.append(to_dataframe(payload, city, variables, ingested_at))
            time.sleep(pause_seconds)  # be polite to the free API
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    return df.drop_duplicates(subset=["city_id", "observed_at"], keep="last")


def write_raw_parquet(df: pd.DataFrame, dataset: str, start: date, end: date) -> Path:
    """Save the raw extract to the local data lake, partitioned by extract date."""
    run_ts = pd.Timestamp.now(tz="UTC").strftime("%Y%m%dT%H%M%SZ")
    folder = RAW_DIR / dataset / f"extract_date={date.today().isoformat()}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{start.isoformat()}_{end.isoformat()}_{run_ts}.parquet"
    df.to_parquet(path, index=False)
    return path
