-- xG training set: StatsBomb men's shots (shoot-outs excluded), on the shared feature schema.
-- provider_xg = StatsBomb's own xG, the benchmark our model is compared against.
select
    shot_id,
    match_id,
    'statsbomb' as source,
    competition_name,
    season_name,
    is_goal,
    x_m,
    y_m,
    {{ shot_distance_m('x_m', 'y_m') }} as distance_m,
    {{ shot_angle_rad('x_m', 'y_m') }} as angle_rad,
    body_part = 'head' as is_header,
    case
        when shot_type = 'Penalty' then 'penalty'
        when shot_type = 'Free Kick' then 'direct_free_kick'
        when shot_type = 'Corner' or play_pattern = 'From Corner' then 'corner'
        when play_pattern = 'From Free Kick' then 'set_piece'
        when play_pattern = 'From Counter' then 'fast_break'
        else 'open_play'
    end as situation,
    is_assisted,
    statsbomb_xg as provider_xg
from {{ ref('slv_statsbomb__shots') }}
where competition_gender = 'male'
  and not is_shootout
