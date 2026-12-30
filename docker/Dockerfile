FROM apache/airflow:2.10.5-python3.11

# Install the project's packages (pandas, duckdb, dbt...) in a separate venv,
# so they don't clash with Airflow's own package versions.
COPY requirements.txt requirements-gcp.txt /tmp/
RUN python -m venv /home/airflow/venv \
 && /home/airflow/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt -r /tmp/requirements-gcp.txt
