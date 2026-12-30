"""Load extracted data into the warehouse.

Loads are idempotent: rows with the same (city_id, observed_at) are replaced,
so running the pipeline twice never creates duplicates.
"""

from __future__ import annotations

import logging
from pathlib import Path

import duckdb
import pandas as pd

from ingestion.config import (
    BQ_RAW_DATASET,
    DATA_DIR,
    DUCKDB_PATH,
    GCP_PROJECT_ID,
    GCS_BUCKET,
    RAW_TABLES,
    WAREHOUSE,
)

log = logging.getLogger(__name__)

KEY_COLUMNS = ["city_id", "observed_at"]


def load_to_duckdb(df: pd.DataFrame, dataset: str, db_path: Path = DUCKDB_PATH) -> int:
    """Upsert rows into raw.<table> in the local DuckDB file."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    table = f"raw.{RAW_TABLES[dataset]}"
    con = duckdb.connect(str(db_path))
    try:
        con.execute("create schema if not exists raw")
        con.register("incoming", df)
        con.execute(f"create table if not exists {table} as select * from incoming where 1 = 0")
        con.execute(
            f"""
            delete from {table} as t
            using incoming as i
            where t.city_id = i.city_id and t.observed_at = i.observed_at
            """
        )
        con.execute(f"insert into {table} by name select * from incoming")
        total = con.execute(f"select count(*) from {table}").fetchone()[0]
    finally:
        con.close()
    log.info("DuckDB %s: upserted %s rows (table now has %s rows)", table, len(df), total)
    return len(df)


def load_to_bigquery(df: pd.DataFrame, dataset: str) -> int:
    """Phase 2: upsert rows into BigQuery using a staging table + MERGE."""
    from google.cloud import bigquery

    if not GCP_PROJECT_ID:
        raise RuntimeError("Set GCP_PROJECT_ID in .env to load into BigQuery")

    client = bigquery.Client(project=GCP_PROJECT_ID)
    dataset_id = f"{GCP_PROJECT_ID}.{BQ_RAW_DATASET}"
    client.create_dataset(dataset_id, exists_ok=True)

    target = f"{dataset_id}.{RAW_TABLES[dataset]}"
    staging = f"{dataset_id}._incoming_{RAW_TABLES[dataset]}"

    job_config = bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
    client.load_table_from_dataframe(df, staging, job_config=job_config).result()

    client.query(
        f"""
        create table if not exists `{target}`
        partition by datetime_trunc(observed_at, day)
        cluster by city_id
        as select * from `{staging}` where false
        """
    ).result()

    columns = list(df.columns)
    updates = ", ".join(f"{c} = s.{c}" for c in columns if c not in KEY_COLUMNS)
    client.query(
        f"""
        merge `{target}` t
        using `{staging}` s
        on t.city_id = s.city_id and t.observed_at = s.observed_at
        when matched then update set {updates}
        when not matched then insert ({", ".join(columns)})
          values ({", ".join("s." + c for c in columns)})
        """
    ).result()
    log.info("BigQuery %s: merged %s rows", target, len(df))
    return len(df)


def upload_to_gcs(local_path: Path) -> str:
    """Phase 2: copy a raw Parquet file to the Google Cloud Storage data lake."""
    from google.cloud import storage

    blob_name = local_path.relative_to(DATA_DIR).as_posix()
    storage.Client(project=GCP_PROJECT_ID).bucket(GCS_BUCKET).blob(blob_name).upload_from_filename(
        str(local_path)
    )
    uri = f"gs://{GCS_BUCKET}/{blob_name}"
    log.info("Uploaded %s", uri)
    return uri


def load(df: pd.DataFrame, dataset: str) -> int:
    if df.empty:
        log.warning("No rows to load for %s", dataset)
        return 0
    if WAREHOUSE == "bigquery":
        return load_to_bigquery(df, dataset)
    return load_to_duckdb(df, dataset)
