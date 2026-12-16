-- StatsBomb Open Data shots (xG training set), with competition context.
-- StatsBomb pitch is 120 x 80 yards-ish units, attacking left to right, so the
-- conversion to the shared 105 x 68 m frame is a straight rescale.
-- Licence: StatsBomb Public Data User Agreement (research use, no redistribution, logo required).
with shots as (
    select payload as p from {{ ref('brz_statsbomb__shots') }}
),

matches as (
    select
        {{ json_str('payload', '$.match_id') }} as match_id,
        {{ json_str('payload', '$.competition.competition_id') }} as competition_id,
        {{ json_str('payload', '$.season.season_id') }} as season_id,
        cast({{ json_str('payload', '$.match_date') }} as date) as match_date
    from {{ ref('brz_statsbomb__matches') }}
),

competitions as (
    select
        {{ json_str('payload', '$.competition_id') }} as competition_id,
        {{ json_str('payload', '$.season_id') }} as season_id,
        {{ json_str('payload', '$.competition_name') }} as competition_name,
        {{ json_str('payload', '$.season_name') }} as season_name,
        {{ json_str('payload', '$.competition_gender') }} as competition_gender,
        {{ json_bool('payload', '$.competition_international') }} as is_international
    from {{ ref('brz_statsbomb__competitions') }}
)

select
    {{ json_str('s.p', '$.id') }} as shot_id,
    {{ json_str('s.p', '$.match_id') }} as match_id,
    c.competition_name,
    c.season_name,
    c.competition_gender,
    c.is_international,
    m.match_date,
    {{ json_int('s.p', '$.period') }} as period,
    {{ json_int('s.p', '$.period') }} = 5 as is_shootout,
    {{ json_int('s.p', '$.minute') }} as minute,
    {{ json_int('s.p', '$.second') }} as second,
    {{ json_str('s.p', '$.team.name') }} as team_name,
    {{ json_str('s.p', '$.player.name') }} as player_name,
    {{ json_str('s.p', '$.position.name') }} as position_name,
    {{ json_str('s.p', '$.play_pattern.name') }} as play_pattern,
    {{ json_str('s.p', '$.shot.type.name') }} as shot_type,
    {{ json_str('s.p', '$.shot.body_part.name') }} as body_part_raw,
    case {{ json_str('s.p', '$.shot.body_part.name') }}
        when 'Right Foot' then 'right_foot'
        when 'Left Foot' then 'left_foot'
        when 'Head' then 'head'
        else 'other'
    end as body_part,
    {{ json_str('s.p', '$.shot.technique.name') }} as technique,
    {{ json_str('s.p', '$.shot.outcome.name') }} as outcome_raw,
    {{ json_str('s.p', '$.shot.outcome.name') }} = 'Goal' as is_goal,
    coalesce({{ json_bool('s.p', '$.shot.first_time') }}, false) as is_first_time,
    coalesce({{ json_bool('s.p', '$.under_pressure') }}, false) as is_under_pressure,
    coalesce({{ json_bool('s.p', '$.shot.one_on_one') }}, false) as is_one_on_one,
    coalesce({{ json_bool('s.p', '$.shot.open_goal') }}, false) as is_open_goal,
    {{ json_str('s.p', '$.shot.key_pass_id') }} is not null as is_assisted,
    {{ json_dbl('s.p', '$.location[0]') }} as sb_x,
    {{ json_dbl('s.p', '$.location[1]') }} as sb_y,
    -- Clamped to the pitch: shots taken directly from a corner are logged up to 0.5 units
    -- past the goal line (6 shots).
    least(greatest({{ json_dbl('s.p', '$.location[0]') }}, 0), 120) * 105.0 / 120.0 as x_m,
    least(greatest({{ json_dbl('s.p', '$.location[1]') }}, 0), 80) * 68.0 / 80.0 as y_m,
    {{ json_dbl('s.p', '$.shot.statsbomb_xg') }} as statsbomb_xg
from shots as s
left join matches as m on m.match_id = {{ json_str('s.p', '$.match_id') }}
left join competitions as c on c.competition_id = m.competition_id and c.season_id = m.season_id
