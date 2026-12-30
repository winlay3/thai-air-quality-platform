-- Clean and rename raw air quality data. One row per city per hour.
-- observed_at is local Thailand time (Asia/Bangkok).

select
    city_id,
    observed_at,
    cast(observed_at as date)          as observed_date,
    extract(hour from observed_at)     as observed_hour,
    pm2_5                              as pm25_ugm3,
    pm10                               as pm10_ugm3,
    carbon_monoxide                    as co_ugm3,
    nitrogen_dioxide                   as no2_ugm3,
    sulphur_dioxide                    as so2_ugm3,
    ozone                              as o3_ugm3,
    us_aqi,
    ingested_at
from {{ source('raw', 'air_quality_hourly') }}
where observed_at is not null
