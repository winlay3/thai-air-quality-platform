# Project brief for Claude

## About me
I'm Win, a junior data analyst / QA tester learning **data engineering**. I'm building this project
for my portfolio and CV. Please **teach while you help**: explain briefly *why* you make each change
and what data engineering idea it shows (idempotency, partitioning, incremental models, testing, etc.).
Keep explanations short and simple. My English is good but not native.

## The project
Thailand Air Quality Data Platform: an ELT pipeline that collects hourly air quality and weather for
16 Thai cities from the free Open-Meteo APIs, stores it in a warehouse, models it with dbt, tests it,
schedules it with Airflow and shows a dashboard. See README.md for the architecture.

## Layout
- `ingestion/` Python extract + load (`config.py`, `extract.py`, `load.py`, `run_pipeline.py`, `sample_data.py`)
- `dbt/` dbt project: `models/staging`, `models/marts`, `tests/`, `seeds/cities.csv` (city list used by Python too)
- `dags/` Airflow DAG · `docker/` + `docker-compose.yml` Airflow in Docker
- `dashboard/` Streamlit app · `tests/` pytest · `.github/workflows/ci.yml` CI

## Commands (run from the project root with `.venv` active)
- Tests: `pytest -q` · Lint: `ruff check .` · Format: `ruff format .`
- Sample data: `python -m ingestion.sample_data --days 14`
- Real data: `python -m ingestion.run_pipeline --days-back 2` (backfill: `--start YYYY-MM-DD --end YYYY-MM-DD`)
- dbt: `cd dbt && dbt build --profiles-dir .` (after a backfill add `--full-refresh`)
- Dashboard: `streamlit run dashboard/streamlit_app.py` · Airflow: `docker compose up --build`

## Rules
- Phase 1 runs fully local and free (DuckDB). Phase 2 switches to GCS + BigQuery via `.env` (`WAREHOUSE`, `DBT_TARGET`).
  Keep both working. dbt SQL must work on both DuckDB and BigQuery: use dbt cross-database macros
  (`dbt.dateadd`, `dbt.date_trunc`, `dbt.concat`, `dbt.type_string`) instead of engine-specific functions.
- Loads must stay **idempotent** (upsert on `city_id, observed_at`). Never append duplicates.
- Every new model gets a description and tests in its `.yml` file. Every new Python function gets a pytest test.
- Never commit secrets: `.env`, `secrets/`, service-account keys. Never hard-code keys or passwords.
- Don't call the real API in tests or CI; use `ingestion/sample_data.py` or fake payloads.
- Keep code simple and readable over clever. Run `ruff check .`, `pytest -q` and `dbt build` before saying a task is done.
- Don't use any real company data (I work at a company; this project must use only public data).

## Roadmap (tick as we go)
- [x] Phase 1a: set up venv, run tests, sample data, `dbt build` passes
- [x] Phase 1b: real data for last 7 days, then backfill 2024–2025
  - [x] last 7 days loaded 2026-12-19 (sample DB kept as `data/warehouse_sample_backup.duckdb`)
  - [x] backfill 2024-01-01 → 2026-12-26 done 2026-12-26, run month by month (one big run failed on a network drop):
        418,944 rows/dataset, 16 cities, 0 duplicates, 0 missing hours, dbt 30/30 pass, pytest 6 pass
  - [ ] idea: add `--batch-days` option to `run_pipeline.py` so batching/checkpointing is built in (+ pytest)
- [x] Phase 1c: Streamlit dashboard with real data, screenshots in README (done 2026-12-26)
  - data logic in `dashboard/data.py` (tested in `tests/test_dashboard_data.py`), UI in `streamlit_app.py` (Altair charts)
  - screenshots in `docs/images/` (taken with headless Edge + Playwright, not a project dependency)
- [x] Phase 1d: Airflow in Docker running hourly (done 2026-12-30; first scheduled run 10:15 UTC succeeded)
  - DAG reloads last 7 days each run (`--days-back 7`), fct incremental lookback 8 days → self-heals gaps up to a week
  - Run ad-hoc pipeline/dbt commands INSIDE the container while Airflow is up (one DuckDB writer):
    `MSYS_NO_PATHCONV=1 docker compose exec -w /opt/project airflow /home/airflow/venv/bin/python -m ingestion.run_pipeline ...`
- [ ] Phase 1e: push to GitHub, CI green
- [ ] Phase 2a: GCP project, GCS bucket, BigQuery datasets (optional: Terraform in `infra/`)
- [ ] Phase 2b: pipeline + dbt running on BigQuery, Looker Studio dashboard
- [ ] Phase 3 (stretch): alerts for high PM2.5, burning-season analysis, data docs (`dbt docs generate`)
- [ ] Final: README polish, architecture diagram image, CV bullets with real numbers (rows, cities, tests)
