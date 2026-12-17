{{ config(tags=['needs_data']) }}
-- All three shot sources are converted to one 105 x 68 m frame (attacked goal at x = 105).
-- Penalties are the anchor: the spot is at x = 94 m, y = 34 m. Each source's average
-- penalty location must sit within 1 m of it, otherwise a coordinate conversion is wrong.
-- (Opta and StatsBomb log penalties on the spot; Wyscout's are noisier, averaging ~0.6 m short.)
with penalties as (
    select 'espn' as source, x_m, y_m from {{ ref('slv_espn__shots') }}
    where situation = 'penalty' and not is_shootout and has_location
    union all
    select 'statsbomb', x_m, y_m from {{ ref('slv_statsbomb__shots') }}
    where shot_type = 'Penalty' and not is_shootout
    union all
    select 'wyscout', x_m, y_m from {{ ref('slv_wyscout__shots') }}
    where situation = 'penalty' and not is_shootout
)
select source, avg(x_m) as avg_x_m, avg(y_m) as avg_y_m
from penalties
group by source
having abs(avg(x_m) - 94) > 1 or abs(avg(y_m) - 34) > 1
