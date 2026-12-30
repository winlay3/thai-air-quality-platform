# Thailand Air Quality Data Platform

An end-to-end **ELT data pipeline** that collects hourly air quality (PM2.5, PM10, AQI) and weather
for 16 Thai cities, stores the history in a data warehouse, models it with **dbt**, tests the data,
runs on a schedule with **Airflow**, and shows the results in a dashboard.

```
Open-Meteo APIs (free, no key)
      │  Python: extract with retries, chunking, logging
      ▼
data/raw/…/*.parquet            ← data lake (Phase 2: Google Cloud Storage)
      │  idempotent upsert (no duplicates)
      ▼
Warehouse: raw tables           ← DuckDB locally (Phase 2: BigQuery)
      │  dbt: staging → marts, incremental model, 20+ data tests
      ▼
marts.fct_air_quality_hourly · marts.daily_city_air_quality · marts.monthly_city_ranking
      │
      ▼
Streamlit dashboard

Orchestration: Airflow (Docker) runs hourly · CI: GitHub Actions (ruff, pytest, dbt build)
```

## Tech stack
Python · requests · pandas · Parquet · DuckDB · dbt · Airflow · Docker · GitHub Actions · Streamlit
· (Phase 2) Google Cloud Storage · BigQuery

## Dashboard

Real data: **418,944 hourly rows per dataset** (16 cities, Jan 2024 – Dec 2026), built from the dbt marts.

![Seasonal heatmap: average PM2.5 by city and month](docs/images/dashboard_seasonal_heatmap.png)

**What the data shows**
- **Burning season in the North and Northeast (Mar–Apr):** Chiang Rai and Chiang Mai go far above the
  Thai daily standard (37.5 µg/m³) every spring, with monthly averages up to ~67 µg/m³ in 2026.
- **Bangkok has a different season (Oct–Feb):** cool, still air traps traffic and industry smoke.
  Bangkok has the highest average PM2.5 over the whole period.
- **The South stays clean all year:** Phuket, Surat Thani and Hat Yai have the lowest averages.

![Monthly PM2.5 trend for Bangkok, Chiang Mai, Chiang Rai and Phuket](docs/images/dashboard_monthly_trend.png)

<details>
<summary>Full dashboard (KPIs, heatmap, trend, city ranking, map)</summary>

![Full dashboard](docs/images/dashboard_full.png)
</details>

---

## Part 1 – Set up VS Code (one time)

1. **Install**
   - [Python 3.11 or 3.12](https://www.python.org/downloads/) (on Windows, tick *Add Python to PATH*)
   - [Git](https://git-scm.com/downloads)
   - [VS Code](https://code.visualstudio.com/)
   - [Docker Desktop](https://www.docker.com/products/docker-desktop/) (needed in Step 6 for Airflow)
2. **Open the project**: unzip this folder → VS Code → *File → Open Folder…* → choose `thai-air-quality-platform`.
3. **Install the recommended extensions**: VS Code shows a pop-up "This workspace has extension
   recommendations" → *Install All*. (Python, Ruff, dbt Power User, Docker, YAML, Rainbow CSV, GitLens, Claude Code.)
4. **Open a terminal** in VS Code: *Terminal → New Terminal*.

## Part 2 – Run the project

### Step 1. Create a virtual environment and install packages

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
```
If PowerShell blocks the activate script, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Mac / Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```
Then press `Ctrl+Shift+P` → *Python: Select Interpreter* → choose `.venv`.

### Step 2. Run the unit tests
```bash
pytest -q
```

### Step 3. Try the pipeline with sample data (no internet needed)
```bash
python -m ingestion.sample_data --days 14
cd dbt
dbt build --profiles-dir .
cd ..
```
You should see `Completed successfully`. dbt created the tables and ran all data tests.

### Step 4. Get real data
```bash
# delete the sample warehouse first so fake data doesn't mix with real data
#   Windows:  del data\warehouse.duckdb      Mac/Linux:  rm data/warehouse.duckdb
python -m ingestion.run_pipeline --days-back 7
cd dbt && dbt build --profiles-dir . --full-refresh && cd ..
```
Backfill history (takes a few minutes; air quality history starts around 2022-08):
```bash
python -m ingestion.run_pipeline --start 2024-01-01 --end 2025-12-31
cd dbt && dbt build --profiles-dir . --full-refresh && cd ..
```

### Step 5. Open the dashboard
```bash
streamlit run dashboard/streamlit_app.py
```

### Step 6. Schedule it with Airflow (Docker)
```bash
docker compose up --build
```
Open http://localhost:8080 → user `admin`, password in `airflow_home/standalone_admin_password.txt`.
Turn on the DAG `thai_air_quality_hourly`. It runs every hour: extract → load → freshness check → dbt build.
Stop it with `Ctrl+C` then `docker compose down`.

### Step 7. Push to GitHub
```bash
git init
git add .
git commit -m "Initial pipeline: extract, load, dbt models, tests"
git branch -M main
git remote add origin https://github.com/<your-username>/thai-air-quality-platform.git
git push -u origin main
```
GitHub Actions then runs lint, tests and `dbt build` on every push (see the *Actions* tab).

## Part 3 – Phase 2: move to Google Cloud (BigQuery + GCS)
1. Create a Google Cloud project, enable BigQuery and Cloud Storage, create a bucket (region `asia-southeast1`).
2. Create a service account with *BigQuery Admin* and *Storage Object Admin*, download its JSON key to `secrets/gcp-key.json` (never commit it).
3. In `.env` set `WAREHOUSE=bigquery`, `DBT_TARGET=prod`, `GCP_PROJECT_ID`, `GCS_BUCKET`, `GOOGLE_APPLICATION_CREDENTIALS`.
4. `pip install -r requirements-gcp.txt`
5. Run the pipeline and dbt again. dbt reads environment variables from your shell, so load `.env` into the terminal first (or set them in the terminal).
6. Connect Looker Studio to the BigQuery `marts` tables for a public dashboard link.

## Data model
| Model | Grain | Purpose |
|---|---|---|
| `stg_air_quality`, `stg_weather` | city × hour | Cleaned, renamed raw data |
| `dim_city` | city | City, province, region, coordinates |
| `fct_air_quality_hourly` | city × hour | Air quality + weather + AQI category (incremental) |
| `daily_city_air_quality` | city × day | Daily averages, WHO / Thai standard flags |
| `monthly_city_ranking` | city × month | Worst-air ranking per month |

## Data quality
- Python: idempotent upserts on `(city_id, observed_at)`, retries with backoff, unit tests.
- dbt: not-null, unique, relationship and accepted-values tests, range checks, max 24 hours per day, source freshness.

## Ideas to extend
- Add more cities or pollutants · alerts when PM2.5 is high · burning-season analysis (Jan–Apr, North)
- Terraform for cloud resources · data contracts · a streaming version with Kafka

Data: [Open-Meteo](https://open-meteo.com/) (CC BY 4.0).
