from datetime import date

import pandas as pd
import pytest

from dashboard.data import (
    city_ranking,
    filter_daily,
    monthly_trend,
    seasonal_profile,
    summary_metrics,
)


@pytest.fixture
def daily() -> pd.DataFrame:
    """Tiny fake version of marts.daily_city_air_quality."""
    rows = [
        # city, region, date, pm25, over Thai standard
        ("Chiang Mai", "North", "2024-03-01", 80.0, True),
        ("Chiang Mai", "North", "2024-03-02", 60.0, True),
        ("Chiang Mai", "North", "2024-07-01", 10.0, False),
        ("Chiang Mai", "North", "2025-03-01", 40.0, True),
        ("Phuket", "South", "2024-03-01", 8.0, False),
        ("Phuket", "South", "2024-07-01", 6.0, False),
    ]
    df = pd.DataFrame(
        rows, columns=["city_name", "region", "observed_date", "avg_pm25_ugm3", "exceeds_thai_standard"]
    )
    df["observed_date"] = pd.to_datetime(df["observed_date"])
    return df


def test_filter_daily_keeps_region_and_inclusive_dates(daily):
    view = filter_daily(daily, ["North"], date(2024, 3, 1), date(2024, 3, 2))
    assert len(view) == 2
    assert set(view["city_name"]) == {"Chiang Mai"}


def test_summary_metrics(daily):
    m = summary_metrics(daily)
    assert m["days_over_thai"] == 3
    assert m["worst_city"] == "Chiang Mai"
    assert m["cleanest_city"] == "Phuket"
    assert m["avg_pm25"] == pytest.approx(34.0)


def test_summary_metrics_on_empty_selection_does_not_crash(daily):
    m = summary_metrics(daily.iloc[0:0])
    assert m["avg_pm25"] is None and m["worst_city"] is None and m["days_over_thai"] == 0


def test_monthly_trend_averages_per_calendar_month(daily):
    trend = monthly_trend(daily, ["Chiang Mai"])
    march_2024 = trend[trend["month"] == pd.Timestamp("2024-03-01")]
    assert march_2024["avg_pm25_ugm3"].item() == 70.0  # (80 + 60) / 2
    assert set(trend["city_name"]) == {"Chiang Mai"}
    assert len(trend) == 3  # 2024-03, 2024-07, 2025-03


def test_seasonal_profile_combines_years_by_month_of_year(daily):
    profile = seasonal_profile(daily)
    cm_march = profile[(profile["city_name"] == "Chiang Mai") & (profile["month"] == "Mar")]
    assert cm_march["avg_pm25_ugm3"].item() == 60.0  # (80 + 60 + 40) / 3, 2024 and 2025 together
    assert cm_march["days_over_thai"].item() == 3


def test_city_ranking_is_worst_first(daily):
    ranking = city_ranking(daily)
    assert list(ranking["city_name"]) == ["Chiang Mai", "Phuket"]
    assert ranking.loc[0, "days_over_thai"] == 3
    assert ranking.loc[1, "days_measured"] == 2
