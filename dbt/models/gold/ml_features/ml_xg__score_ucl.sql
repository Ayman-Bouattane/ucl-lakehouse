-- Shots to score: UCL 2024/25 (ESPN commentary), shoot-outs and shots without location excluded.
select
    shot_id,
    match_id,
    'espn' as source,
    'UEFA Champions League' as competition_name,
    '2024/2025' as season_name,
    is_goal,
    x_m,
    y_m,
    distance_m,
    radians(angle_deg) as angle_rad,
    body_part = 'head' as is_header,
    situation,
    is_assisted,
    cast(null as double) as provider_xg
from {{ ref('fct_shot') }}
where not is_shootout
  and has_location
