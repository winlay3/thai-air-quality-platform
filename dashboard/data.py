"""Data preparation for the dashboard.

Pure pandas functions (no Streamlit, no database), so they are easy to unit test.
Input is the dbt mart `marts.daily_city_air_quality` as a DataFrame.
"""

from __future__ import annotations

from datetime import date

import pandas as pd

THAI_DAILY_STANDARD = 37.5  # µg/m³, Thailand's 24-hour PM2.5 standard (since 2023)
WHO_DAILY_GUIDELINE = 15.0  # µg/m³, WHO 2021 24-hour guideline

MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def filter_daily(daily: pd.DataFrame, regions: list[str], start: date, end: date) -> pd.DataFrame:
    """Keep rows in the chosen regions and date range (both ends included)."""
    dates = pd.to_datetime(daily["observed_date"]).dt.date
    mask = daily["region"].isin(regions) & (dates >= start) & (dates <= end)
    return daily[mask]


def summary_metrics(view: pd.DataFrame) -> dict:
    """Headline numbers for the KPI row. Safe on an empty selection."""
    if view.empty:
        return {"avg_pm25": None, "days_over_thai": 0, "worst_city": None, "cleanest_city": None}
    by_city = view.groupby("city_name")["avg_pm25_ugm3"].mean()
    return {
        "avg_pm25": round(float(view["avg_pm25_ugm3"].mean()), 1),
        "days_over_thai": int(view["exceeds_thai_standard"].sum()),
        "worst_city": by_city.idxmax(),
        "cleanest_city": by_city.idxmin(),
    }


def monthly_trend(view: pd.DataFrame, cities: list[str]) -> pd.DataFrame:
    """Average PM2.5 per city per calendar month, in long format for a line chart."""
    subset = view[view["city_name"].isin(cities)].copy()
    subset["month"] = pd.to_datetime(subset["observed_date"]).dt.to_period("M").dt.to_timestamp()
    return (
        subset.groupby(["city_name", "month"], as_index=False)["avg_pm25_ugm3"]
        .mean()
        .round({"avg_pm25_ugm3": 1})
        .sort_values(["city_name", "month"])
        .reset_index(drop=True)
    )


def seasonal_profile(view: pd.DataFrame) -> pd.DataFrame:
    """Average PM2.5 per city per month of the year (Jan..Dec), across all years.

    This is what shows the seasons: e.g. the North peaks in Mar-Apr (burning season).
    """
    df = view.copy()
    df["month_num"] = pd.to_datetime(df["observed_date"]).dt.month
    out = (
        df.groupby(["region", "city_name", "month_num"], as_index=False)
        .agg(avg_pm25_ugm3=("avg_pm25_ugm3", "mean"), days_over_thai=("exceeds_thai_standard", "sum"))
        .round({"avg_pm25_ugm3": 1})
    )
    out["month"] = out["month_num"].map(lambda m: MONTH_NAMES[m - 1])
    out["days_over_thai"] = out["days_over_thai"].astype(int)
    return out


def city_ranking(view: pd.DataFrame) -> pd.DataFrame:
    """One row per city: average PM2.5 and days over the Thai standard, worst first."""
    return (
        view.groupby(["city_name", "region"], as_index=False)
        .agg(
            avg_pm25_ugm3=("avg_pm25_ugm3", "mean"),
            days_over_thai=("exceeds_thai_standard", "sum"),
            days_measured=("observed_date", "count"),
        )
        .round({"avg_pm25_ugm3": 1})
        .astype({"days_over_thai": int})
        .sort_values("avg_pm25_ugm3", ascending=False)
        .reset_index(drop=True)
    )
