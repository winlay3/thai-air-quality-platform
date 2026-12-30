-- Fails if any reading is physically impossible (likely an API or parsing bug).

select *
from {{ ref('fct_air_quality_hourly') }}
where pm25_ugm3 < 0
   or pm25_ugm3 > 1000
   or pm10_ugm3 < 0
   or us_aqi < 0
   or us_aqi > 500
   or humidity_pct < 0
   or humidity_pct > 100
