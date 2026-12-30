"""Project settings, read from environment variables (.env file)."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_DIR = Path(os.getenv("PROJECT_DIR", Path(__file__).resolve().parents[1]))
DATA_DIR = PROJECT_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
CITIES_FILE = PROJECT_DIR / "dbt" / "seeds" / "cities.csv"
TIMEZONE = "Asia/Bangkok"

# "duckdb" = local warehouse file (Phase 1), "bigquery" = Google Cloud (Phase 2)
WAREHOUSE = os.getenv("WAREHOUSE", "duckdb")
DUCKDB_PATH = Path(os.getenv("DUCKDB_PATH", str(DATA_DIR / "warehouse.duckdb")))

GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID")
BQ_RAW_DATASET = os.getenv("BQ_RAW_DATASET", "raw")
GCS_BUCKET = os.getenv("GCS_BUCKET")  # leave empty to skip the cloud upload

AIR_QUALITY_VARS = [
    "pm2_5",
    "pm10",
    "carbon_monoxide",
    "nitrogen_dioxide",
    "sulphur_dioxide",
    "ozone",
    "us_aqi",
]

WEATHER_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
    "wind_direction_10m",
]

DATASETS = {
    "air_quality": AIR_QUALITY_VARS,
    "weather": WEATHER_VARS,
}

# Raw table name in the warehouse for each dataset
RAW_TABLES = {
    "air_quality": "air_quality_hourly",
    "weather": "weather_hourly",
}


@dataclass(frozen=True)
class City:
    city_id: str
    city_name: str
    province: str
    region: str
    latitude: float
    longitude: float


def load_cities(path: Path = CITIES_FILE) -> list[City]:
    """Read the city list (also used by dbt as a seed)."""
    with open(path, newline="", encoding="utf-8") as f:
        return [
            City(
                city_id=row["city_id"],
                city_name=row["city_name"],
                province=row["province"],
                region=row["region"],
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
            )
            for row in csv.DictReader(f)
        ]
