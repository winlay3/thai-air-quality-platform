"""Dashboard on the local DuckDB warehouse (dbt marts).

Run:  streamlit run dashboard/streamlit_app.py
Note: DuckDB allows only one writer at a time. Stop the dashboard while the pipeline runs
if you see a "could not set lock" error (BigQuery in Phase 2 removes this limit).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

# `streamlit run` puts only dashboard/ on the path; add the project root so `dashboard.data` imports.
PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

from dashboard.data import (  # noqa: E402
    MONTH_NAMES,
    THAI_DAILY_STANDARD,
    city_ranking,
    filter_daily,
    monthly_trend,
    seasonal_profile,
    summary_metrics,
)

DB_PATH = Path(os.getenv("DUCKDB_PATH", PROJECT_DIR / "data" / "warehouse.duckdb"))

# Categorical colors, used in this fixed order (validated colorblind-safe for adjacent lines).
SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
# One-hue sequential ramp for magnitude (light = clean air, dark = polluted).
SEQUENTIAL_BLUES = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
REFERENCE_GRAY = "#8a8a8a"
REGION_ORDER = ["North", "Central", "Northeast", "East", "South"]
DEFAULT_CITIES = ["Bangkok", "Chiang Mai", "Chiang Rai", "Phuket"]

st.set_page_config(page_title="Thailand Air Quality", layout="wide")


@st.cache_data(ttl=600)
def query(sql: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


st.title("Thailand Air Quality (PM2.5)")
st.caption(
    "Source: Open-Meteo Air Quality & Weather APIs · pipeline: Python → DuckDB → dbt → Streamlit · "
    f"Thai 24-hour PM2.5 standard: {THAI_DAILY_STANDARD} µg/m³"
)

daily = query("select * from marts.daily_city_air_quality order by observed_date")
cities = query("select * from marts.dim_city")

if daily.empty:
    st.warning("No data yet. Run the pipeline and `dbt build` first.")
    st.stop()

# ---- Filters (one row, above all charts) ----
all_regions = [r for r in REGION_ORDER if r in set(daily["region"])]
min_date, max_date = daily["observed_date"].min().date(), daily["observed_date"].max().date()
f1, f2 = st.columns([1, 2])
regions = f1.multiselect("Region", all_regions, default=all_regions)
date_range = f2.slider("Dates", min_value=min_date, max_value=max_date, value=(min_date, max_date))

view = filter_daily(daily, regions, *date_range)
if view.empty:
    st.info("No data for this selection. Pick at least one region.")
    st.stop()

# ---- KPI row ----
m = summary_metrics(view)
k1, k2, k3, k4 = st.columns(4)
k1.metric("Average PM2.5 (µg/m³)", m["avg_pm25"])
k2.metric("City-days over Thai standard", f"{m['days_over_thai']:,}")
k3.metric("Most polluted city", m["worst_city"])
k4.metric("Cleanest city", m["cleanest_city"])

# ---- Seasonal heatmap: the main story ----
st.subheader("When is the air worst? Average PM2.5 by month")
st.caption(
    "Each cell = one city's average daily PM2.5 for that month of the year, across all selected years. "
    "Darker = more polluted."
)
profile = seasonal_profile(view)
city_order = (
    profile.assign(region_rank=profile["region"].map(REGION_ORDER.index))
    .groupby(["region_rank", "city_name"], as_index=False)["avg_pm25_ugm3"]
    .mean()
    .sort_values(["region_rank", "avg_pm25_ugm3"], ascending=[True, False])["city_name"]
    .tolist()
)
heatmap = (
    alt.Chart(profile)
    .mark_rect(cornerRadius=2)
    .encode(
        x=alt.X("month:O", sort=MONTH_NAMES, title=None, axis=alt.Axis(labelAngle=0, orient="top")),
        y=alt.Y("city_name:N", sort=city_order, title=None, axis=alt.Axis(labelLimit=200)),
        color=alt.Color(
            "avg_pm25_ugm3:Q",
            scale=alt.Scale(range=SEQUENTIAL_BLUES),
            legend=alt.Legend(title="PM2.5 µg/m³", orient="right"),
        ),
        tooltip=[
            alt.Tooltip("city_name:N", title="City"),
            alt.Tooltip("region:N", title="Region"),
            alt.Tooltip("month:N", title="Month"),
            alt.Tooltip("avg_pm25_ugm3:Q", title="Avg PM2.5 (µg/m³)", format=".1f"),
            alt.Tooltip("days_over_thai:Q", title="Days over Thai standard"),
        ],
    )
    .properties(height=max(220, 26 * len(city_order)))
    .configure_scale(bandPaddingInner=0.08)
)
st.altair_chart(heatmap, width="stretch")

# ---- Monthly trend for chosen cities ----
st.subheader("Monthly trend")
city_names = sorted(view["city_name"].unique())
chosen = st.multiselect(
    "Cities to compare (up to 4)",
    city_names,
    default=[c for c in DEFAULT_CITIES if c in city_names],
    max_selections=len(SERIES_COLORS),
)
if chosen:
    trend = monthly_trend(view, chosen)
    color = alt.Color(
        "city_name:N",
        scale=alt.Scale(domain=chosen, range=SERIES_COLORS[: len(chosen)]),
        legend=alt.Legend(title=None, orient="top"),
    )
    hover = alt.selection_point(fields=["month"], nearest=True, on="pointerover", empty=False)
    base = alt.Chart(trend).encode(
        x=alt.X("month:T", title=None, axis=alt.Axis(format="%b %Y", grid=False)),
        y=alt.Y("avg_pm25_ugm3:Q", title="Avg PM2.5 (µg/m³)"),
    )
    lines = base.mark_line(strokeWidth=2).encode(color=color)
    points = base.mark_point(size=60, filled=True).encode(
        color=color, opacity=alt.condition(hover, alt.value(1), alt.value(0))
    )
    rule = (
        base.mark_rule(color=REFERENCE_GRAY)
        .encode(
            opacity=alt.condition(hover, alt.value(0.6), alt.value(0)),
            tooltip=[
                alt.Tooltip("month:T", title="Month", format="%B %Y"),
                alt.Tooltip("city_name:N", title="City"),
                alt.Tooltip("avg_pm25_ugm3:Q", title="Avg PM2.5 (µg/m³)", format=".1f"),
            ],
        )
        .add_params(hover)
    )
    standard = (
        alt.Chart(pd.DataFrame({"y": [THAI_DAILY_STANDARD]}))
        .mark_rule(color=REFERENCE_GRAY, strokeDash=[4, 4])
        .encode(y="y:Q")
    )
    standard_label = (
        alt.Chart(pd.DataFrame({"y": [THAI_DAILY_STANDARD], "label": ["Thai daily standard"]}))
        .mark_text(align="left", dx=4, dy=-6, color=REFERENCE_GRAY)
        .encode(y="y:Q", x=alt.value(0), text="label:N")
    )
    st.altair_chart(
        (lines + points + rule + standard + standard_label).properties(height=320),
        width="stretch",
    )
else:
    st.info("Pick at least one city to see the trend.")

# ---- Ranking + map ----
left, right = st.columns(2)
ranking = city_ranking(view)
with left:
    st.subheader("City ranking")
    st.caption("Average PM2.5 over the selected period, most polluted first.")
    bars = (
        alt.Chart(ranking)
        .mark_bar(color=SERIES_COLORS[0], cornerRadiusEnd=4, height={"band": 0.7})
        .encode(
            x=alt.X("avg_pm25_ugm3:Q", title="Avg PM2.5 (µg/m³)"),
            y=alt.Y("city_name:N", sort="-x", title=None, axis=alt.Axis(labelLimit=200)),
            tooltip=[
                alt.Tooltip("city_name:N", title="City"),
                alt.Tooltip("region:N", title="Region"),
                alt.Tooltip("avg_pm25_ugm3:Q", title="Avg PM2.5 (µg/m³)", format=".1f"),
                alt.Tooltip("days_over_thai:Q", title="Days over Thai standard"),
            ],
        )
    )
    labels = bars.mark_text(align="left", dx=4).encode(text=alt.Text("avg_pm25_ugm3:Q", format=".1f"))
    st.altair_chart((bars + labels).properties(height=26 * len(ranking)), width="stretch")
with right:
    st.subheader("Where the cities are")
    st.caption("Bigger circle = higher average PM2.5.")
    map_df = cities.merge(ranking, on="city_name", how="inner")
    map_df["radius_m"] = map_df["avg_pm25_ugm3"] * 1500
    st.map(map_df, latitude="latitude", longitude="longitude", size="radius_m", color=SERIES_COLORS[0])

# ---- Table view (accessibility + for people who want exact numbers) ----
with st.expander("Show data table"):
    st.dataframe(
        ranking.rename(
            columns={
                "city_name": "City",
                "region": "Region",
                "avg_pm25_ugm3": "Avg PM2.5 (µg/m³)",
                "days_over_thai": "Days over Thai standard",
                "days_measured": "Days measured",
            }
        ),
        hide_index=True,
        width="stretch",
    )
