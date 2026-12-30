-- Clean and rename raw weather data. One row per city per hour.

select
    city_id,
    observed_at,
    temperature_2m          as temperature_c,
    relative_humidity_2m    as humidity_pct,
    precipitation           as precipitation_mm,
    wind_speed_10m          as wind_speed_kmh,
    wind_direction_10m      as wind_direction_deg,
    ingested_at
from {{ source('raw', 'weather_hourly') }}
where observed_at is not null
