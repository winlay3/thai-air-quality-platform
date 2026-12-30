-- Which cities had the worst air each month? (rank 1 = worst)

with monthly as (
    select
        city_id,
        city_name,
        region,
        observed_month,
        avg(avg_pm25_ugm3)                                              as avg_pm25_ugm3,
        sum(case when exceeds_thai_standard then 1 else 0 end)          as days_over_thai_standard,
        sum(case when exceeds_who_guideline then 1 else 0 end)          as days_over_who_guideline,
        count(*)                                                        as days_measured
    from {{ ref('daily_city_air_quality') }}
    group by city_id, city_name, region, observed_month
)

select
    *,
    rank() over (partition by observed_month order by avg_pm25_ugm3 desc) as pm25_rank
from monthly
