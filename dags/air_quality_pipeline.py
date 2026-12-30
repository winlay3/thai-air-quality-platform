"""Airflow DAG: hourly extract -> load -> freshness check -> dbt build (models + tests)."""

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT_DIR = "/opt/project"
VENV_BIN = "/home/airflow/venv/bin"  # Python + dbt live in their own venv (see docker/Dockerfile)

default_args = {
    "owner": "win",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="thai_air_quality_hourly",
    description="Open-Meteo air quality + weather for Thai cities -> warehouse -> dbt",
    start_date=datetime(2026, 1, 1),
    schedule="15 * * * *",  # every hour at minute 15
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["air-quality", "elt", "dbt"],
) as dag:
    # Reload the last 7 days on every run (still 1 API call per city). If the PC/Docker was off
    # for up to a week, the next run fills the gap by itself. Safe because the load is an upsert.
    # Keep this in step with the lookback in dbt/models/marts/fct_air_quality_hourly.sql.
    extract_load = BashOperator(
        task_id="extract_and_load",
        bash_command=f"cd {PROJECT_DIR} && {VENV_BIN}/python -m ingestion.run_pipeline --days-back 7",
    )

    check_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"cd {PROJECT_DIR}/dbt && {VENV_BIN}/dbt source freshness --profiles-dir .",
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {PROJECT_DIR}/dbt && {VENV_BIN}/dbt build --profiles-dir .",
    )

    extract_load >> check_freshness >> dbt_build
