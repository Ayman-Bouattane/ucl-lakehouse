-- Wyscout public dataset shots (xG transfer test), incl. direct free kicks and penalties.
-- Wyscout positions are on a 100 x 100 grid, attacking towards x = 100; converted to the
-- shared 105 x 68 m frame through pitch landmarks (macros/pitch_frame.sql).
-- Tags (see brz_wyscout__tags): 101 goal, 401 left foot, 402 right foot, 403 head/body,
-- 1901 counter attack, 2101 blocked, 1801 accurate. Licence: CC BY 4.0 (Pappalardo et al., 2019).
with shots as (
    select payload as p from {{ ref('brz_wyscout__shots') }}
),

tags as (
    select
        {{ json_str('p', '$.id') }} as shot_id,
        {{ json_unnest('p', '$.tags') }} as tag
    from shots
),

tag_flags as (
    select
        shot_id,
        max(case when {{ json_int('tag', '$.id') }} = 101 then 1 else 0 end) = 1 as is_goal,
        max(case when {{ json_int('tag', '$.id') }} = 401 then 1 else 0 end) = 1 as is_left_foot,
        max(case when {{ json_int('tag', '$.id') }} = 402 then 1 else 0 end) = 1 as is_right_foot,
        max(case when {{ json_int('tag', '$.id') }} = 403 then 1 else 0 end) = 1 as is_head_or_body,
        max(case when {{ json_int('tag', '$.id') }} = 1901 then 1 else 0 end) = 1 as is_counter_attack,
        max(case when {{ json_int('tag', '$.id') }} = 2101 then 1 else 0 end) = 1 as is_blocked,
        max(case when {{ json_int('tag', '$.id') }} = 1801 then 1 else 0 end) = 1 as is_on_target
    from tags
    group by shot_id
),

matches as (
    select
        {{ json_str('payload', '$.wyId') }} as match_id,
        {{ json_str('payload', '$.competitionId') }} as competition_id,
        cast({{ json_str('payload', '$.dateutc') }} as date) as match_date
    from {{ ref('brz_wyscout__matches') }}
),

competitions as (
    select
        {{ json_str('payload', '$.wyId') }} as competition_id,
        {{ json_str('payload', '$.name') }} as competition_name
    from {{ ref('brz_wyscout__competitions') }}
)

select
    {{ json_str('s.p', '$.id') }} as shot_id,
    {{ json_str('s.p', '$.matchId') }} as match_id,
    c.competition_name,
    m.match_date,
    {{ json_str('s.p', '$.matchPeriod') }} as match_period,
    {{ json_str('s.p', '$.matchPeriod') }} = 'P' as is_shootout,
    {{ json_dbl('s.p', '$.eventSec') }} as event_seconds,
    {{ json_str('s.p', '$.teamId') }} as team_id,
    {{ json_str('s.p', '$.playerId') }} as player_id,
    {{ json_str('s.p', '$.subEventName') }} as sub_event,
    case {{ json_str('s.p', '$.subEventName') }}
        when 'Penalty' then 'penalty'
        when 'Free kick shot' then 'direct_free_kick'
        else 'open_play'
    end as situation,
    case
        when f.is_head_or_body then 'head'
        when f.is_right_foot then 'right_foot'
        when f.is_left_foot then 'left_foot'
        else 'other'
    end as body_part,
    f.is_goal,
    f.is_counter_attack,
    f.is_blocked,
    f.is_on_target,
    {{ json_dbl('s.p', '$.positions[0].x') }} as wy_x,
    {{ json_dbl('s.p', '$.positions[0].y') }} as wy_y,
    {{ pitch_x_m(json_dbl('s.p', '$.positions[0].x'), 'wyscout') }} as x_m,
    {{ pitch_y_m(json_dbl('s.p', '$.positions[0].y'), 'wyscout') }} as y_m
from shots as s
left join tag_flags as f on f.shot_id = {{ json_str('s.p', '$.id') }}
left join matches as m on m.match_id = {{ json_str('s.p', '$.matchId') }}
left join competitions as c on c.competition_id = m.competition_id
