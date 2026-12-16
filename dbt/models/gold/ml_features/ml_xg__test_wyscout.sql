-- xG transfer test set: Wyscout shots (shoot-outs excluded) on the shared feature schema.
-- Wyscout shot events don't say whether a shot came from a corner, an indirect set piece or
-- an assist, so those fall back to open_play / null: a known feature gap of this test set.
select
    shot_id,
    match_id,
    'wyscout' as source,
    competition_name,
    '2017/2018' as season_name,
    is_goal,
    x_m,
    y_m,
    {{ shot_distance_m('x_m', 'y_m') }} as distance_m,
    {{ shot_angle_rad('x_m', 'y_m') }} as angle_rad,
    body_part = 'head' as is_header,
    case
        when situation in ('penalty', 'direct_free_kick') then situation
        when is_counter_attack then 'fast_break'
        else 'open_play'
    end as situation,
    cast(null as boolean) as is_assisted,
    cast(null as double) as provider_xg
from {{ ref('slv_wyscout__shots') }}
where not is_shootout
