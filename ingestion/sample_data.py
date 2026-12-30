"""Create fake but realistic data, so you can test dbt without calling the API.

Used by CI (GitHub Actions) and for quick local tests:
    python -m ingestion.sample_data --days 14
"""

from __future__ import annotations

import argparse
import logging

import numpy as np
import pandas as pd

from ingestion.config import AIR_QUALITY_VARS, WEATHER_VARS, load_cities
from ingestion.load import load_to_duckdb

log = logging.getLogger(__name__)


def make_sample(days: int, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    end = pd.Timestamp.now().floor("h")
    hours = pd.date_range(end - pd.Timedelta(days=days), end, freq="h")
    ingested_at = pd.Timestamp.now(tz="UTC")
    air_rows, weather_rows = [], []
    for city in load_cities():
        base = 45 if city.region == "North" else 25
        pm25 = np.clip(base + 15 * np.sin(np.arange(len(hours)) / 24 * 2 * np.pi)
                       + rng.normal(0, 8, len(hours)), 1, 400)
        air = pd.DataFrame({"city_id": city.city_id, "observed_at": hours})
        air["pm2_5"] = pm25
        air["pm10"] = pm25 * 1.4
        air["carbon_monoxide"] = rng.uniform(150, 600, len(hours))
        air["nitrogen_dioxide"] = rng.uniform(2, 40, len(hours))
        air["sulphur_dioxide"] = rng.uniform(1, 15, len(hours))
        air["ozone"] = rng.uniform(10, 90, len(hours))
        air["us_aqi"] = np.clip(pm25 * 2.2, 0, 500).round()
        air["ingested_at"] = ingested_at
        air_rows.append(air[["city_id", "observed_at", *AIR_QUALITY_VARS, "ingested_at"]])

        weather = pd.DataFrame({"city_id": city.city_id, "observed_at": hours})
        weather["temperature_2m"] = 28 + 4 * np.sin(np.arange(len(hours)) / 24 * 2 * np.pi)
        weather["relative_humidity_2m"] = rng.uniform(45, 95, len(hours))
        weather["precipitation"] = np.where(rng.random(len(hours)) < 0.1, rng.uniform(0, 8, len(hours)), 0.0)
        weather["wind_speed_10m"] = rng.uniform(0, 20, len(hours))
        weather["wind_direction_10m"] = rng.uniform(0, 360, len(hours))
        weather["ingested_at"] = ingested_at
        weather_rows.append(weather[["city_id", "observed_at", *WEATHER_VARS, "ingested_at"]])
    return pd.concat(air_rows, ignore_index=True), pd.concat(weather_rows, ignore_index=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=14)
    args = parser.parse_args()
    air, weather = make_sample(args.days)
    load_to_duckdb(air, "air_quality")
    load_to_duckdb(weather, "weather")


if __name__ == "__main__":
    main()
