from datetime import date
from itertools import pairwise

import duckdb
import pandas as pd
import pytest

from ingestion.config import City, load_cities
from ingestion.extract import (
    AIR_QUALITY_URL,
    WEATHER_ARCHIVE_URL,
    WEATHER_FORECAST_URL,
    date_chunks,
    endpoint_for,
    to_dataframe,
)
from ingestion.load import load_to_duckdb

CITY = City("test_city", "Test City", "Test", "North", 18.0, 99.0)


def test_cities_file_is_valid():
    cities = load_cities()
    ids = [c.city_id for c in cities]
    assert len(ids) == len(set(ids)), "city_id must be unique"
    for c in cities:
        assert 5 < c.latitude < 21 and 97 < c.longitude < 106, f"{c.city_id} is outside Thailand"


def test_date_chunks_cover_range_without_gaps():
    chunks = date_chunks(date(2024, 1, 1), date(2024, 3, 15), days=31)
    assert chunks[0][0] == date(2024, 1, 1)
    assert chunks[-1][1] == date(2024, 3, 15)
    for (_, prev_end), (next_start, _) in pairwise(chunks):
        assert (next_start - prev_end).days == 1


def test_date_chunks_rejects_bad_range():
    with pytest.raises(ValueError):
        date_chunks(date(2024, 2, 1), date(2024, 1, 1))


def test_endpoint_choice():
    today = date(2026, 12, 18)
    assert endpoint_for("air_quality", date(2024, 1, 1), today) == AIR_QUALITY_URL
    assert endpoint_for("weather", date(2026, 12, 16), today) == WEATHER_FORECAST_URL
    assert endpoint_for("weather", date(2024, 1, 1), today) == WEATHER_ARCHIVE_URL


def test_to_dataframe_handles_missing_values():
    payload = {
        "hourly": {
            "time": ["2026-01-01T00:00", "2026-01-01T01:00"],
            "pm2_5": [12.5, None],
        }
    }
    df = to_dataframe(payload, CITY, ["pm2_5", "pm10"], pd.Timestamp.now(tz="UTC"))
    assert list(df.columns) == ["city_id", "observed_at", "pm2_5", "pm10", "ingested_at"]
    assert len(df) == 2
    assert df["pm2_5"].isna().sum() == 1
    assert df["pm10"].isna().all()


def test_load_is_idempotent(tmp_path):
    db = tmp_path / "test.duckdb"
    payload = {"hourly": {"time": ["2026-01-01T00:00", "2026-01-01T01:00"], "pm2_5": [10.0, 20.0]}}
    df = to_dataframe(payload, CITY, ["pm2_5"], pd.Timestamp.now(tz="UTC"))

    load_to_duckdb(df, "air_quality", db_path=db)
    load_to_duckdb(df, "air_quality", db_path=db)  # same data again

    con = duckdb.connect(str(db))
    assert con.execute("select count(*) from raw.air_quality_hourly").fetchone()[0] == 2
    con.close()
