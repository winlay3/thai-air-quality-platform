-- A city can't have more than 24 hourly readings in one day.
-- If this fails, duplicates got into the data.

select *
from {{ ref('daily_city_air_quality') }}
where hours_measured > 24
