-- City dimension, from the seed file dbt/seeds/cities.csv

select
    city_id,
    city_name,
    province,
    region,
    latitude,
    longitude
from {{ ref('cities') }}
