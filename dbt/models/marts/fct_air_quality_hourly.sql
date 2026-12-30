{{
    config(
        materialized='incremental',
        unique_key=['city_id', 'observed_at']
    )
}}

-- Fact table: hourly air quality joined with weather, one row per city per hour.
-- Incremental: each run only reprocesses the last 8 days (late data is fixed by the upsert).
-- 8 days covers the Airflow DAG's 7-day reload (--days-back 7) plus today's forecast hours.
-- After a big historical backfill, rebuild everything with:  dbt build --full-refresh

with air as (
    select * from {{ ref('stg_air_quality') }}
    {% if is_incremental() %}
    where observed_at >= {{ dbt.dateadd('day', -8, '(select max(observed_at) from ' ~ this ~ ')') }}
    {% endif %}
),

weather as (
    select * from {{ ref('stg_weather') }}
)

select
    {{ dbt.concat(['air.city_id', "'|'", 'cast(air.observed_at as ' ~ dbt.type_string() ~ ')']) }} as city_hour_key,
    air.city_id,
    air.observed_at,
    air.observed_date,
    air.observed_hour,
    air.pm25_ugm3,
    air.pm10_ugm3,
    air.co_ugm3,
    air.no2_ugm3,
    air.so2_ugm3,
    air.o3_ugm3,
    air.us_aqi,
    case
        when air.us_aqi is null then null
        when air.us_aqi <= 50  then 'Good'
        when air.us_aqi <= 100 then 'Moderate'
        when air.us_aqi <= 150 then 'Unhealthy for Sensitive Groups'
        when air.us_aqi <= 200 then 'Unhealthy'
        when air.us_aqi <= 300 then 'Very Unhealthy'
        else 'Hazardous'
    end as aqi_category,
    weather.temperature_c,
    weather.humidity_pct,
    weather.precipitation_mm,
    weather.wind_speed_kmh,
    weather.wind_direction_deg,
    air.ingested_at
from air
left join weather
    on air.city_id = weather.city_id
   and air.observed_at = weather.observed_at
