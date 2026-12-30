-- One row per city per day: the main table for dashboards.
-- WHO 2021 guideline: 24-hour average PM2.5 should not exceed 15 µg/m³.
-- Thailand's 24-hour PM2.5 standard: 37.5 µg/m³.

with daily as (
    select
        city_id,
        observed_date,
        count(*)                       as hours_measured,
        avg(pm25_ugm3)                 as avg_pm25_ugm3,
        max(pm25_ugm3)                 as max_pm25_ugm3,
        avg(pm10_ugm3)                 as avg_pm10_ugm3,
        avg(us_aqi)                    as avg_us_aqi,
        max(us_aqi)                    as max_us_aqi,
        avg(temperature_c)             as avg_temperature_c,
        avg(humidity_pct)              as avg_humidity_pct,
        sum(precipitation_mm)          as total_precipitation_mm,
        avg(wind_speed_kmh)            as avg_wind_speed_kmh
    from {{ ref('fct_air_quality_hourly') }}
    group by city_id, observed_date
)

select
    {{ dbt.concat(['daily.city_id', "'|'", 'cast(daily.observed_date as ' ~ dbt.type_string() ~ ')']) }} as city_date_key,
    daily.city_id,
    city.city_name,
    city.province,
    city.region,
    daily.observed_date,
    {{ dbt.date_trunc('month', 'daily.observed_date') }} as observed_month,
    daily.hours_measured,
    round(daily.avg_pm25_ugm3, 1)          as avg_pm25_ugm3,
    round(daily.max_pm25_ugm3, 1)          as max_pm25_ugm3,
    round(daily.avg_pm10_ugm3, 1)          as avg_pm10_ugm3,
    round(daily.avg_us_aqi, 0)             as avg_us_aqi,
    daily.max_us_aqi,
    daily.avg_pm25_ugm3 > 15               as exceeds_who_guideline,
    daily.avg_pm25_ugm3 > 37.5             as exceeds_thai_standard,
    round(daily.avg_temperature_c, 1)      as avg_temperature_c,
    round(daily.avg_humidity_pct, 1)       as avg_humidity_pct,
    round(daily.total_precipitation_mm, 1) as total_precipitation_mm,
    round(daily.avg_wind_speed_kmh, 1)     as avg_wind_speed_kmh
from daily
left join {{ ref('dim_city') }} as city
    on daily.city_id = city.city_id
