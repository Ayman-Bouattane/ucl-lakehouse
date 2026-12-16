-- One row per shot in UCL 2024/25, from ESPN's match commentary.
-- The commentary follows a fixed template ("Attempt missed. X (Team) right footed shot from
-- the centre of the box ... Assisted by Y with a cross following a corner."), so body part,
-- situation and assist type are parsed from it with portable LIKE patterns.
-- Coordinates are Opta's (ESPN's feed provider): field_x = distance from the attacked goal line
-- as a share of HALF the pitch, i.e. Opta x = 100 - 50 * field_x (every penalty is at Opta
-- x = 88.5); field_y = Opta y / 100. The Opta grid is not proportional to metres, so x_m / y_m
-- go through pitch landmarks (macros/pitch_frame.sql), not a straight rescale.
-- (0, 0) means "no location recorded" (3.6% of shots) and becomes null.
-- x_m / y_m put every shot source in one frame: 105 x 68 m pitch, attacked goal at x_m = 105.
-- Own goals are not shots and are excluded.
{% set shot_types = [
    'Goal', 'Goal - Header', 'Goal - Volley', 'Goal - Free-kick',
    'Shot On Target', 'Shot Off Target', 'Shot Blocked', 'Shot Hit Woodwork',
    'Penalty - Scored', 'Penalty - Saved', 'Penalty - Missed', 'Penalty - Hit Woodwork'
] %}

with summaries as (
    select payload as p from {{ ref('brz_espn__match_summary') }}
),

items as (
    select
        {{ json_str('p', '$.header.id') }} as match_id,
        {{ json_unnest('p', '$.commentary') }} as item
    from summaries
),

plays as (
    select
        match_id,
        {{ json_int('item', '$.sequence') }} as sequence,
        {{ json_obj('item', '$.play') }} as play
    from items
),

shots as (
    select
        match_id,
        sequence,
        {{ json_str('play', '$.id') }} as play_id,
        {{ json_str('play', '$.type.text') }} as play_type,
        {{ json_int('play', '$.period.number') }} as period,
        {{ json_dbl('play', '$.clock.value') }} as clock_seconds,
        {{ json_str('play', '$.clock.displayValue') }} as clock_display,
        {{ json_str('play', '$.team.displayName') }} as team_name,
        {{ json_str('play', '$.participants[0].athlete.displayName') }} as shooter_name,
        {{ json_str('play', '$.participants[1].athlete.displayName') }} as assister_name,
        {{ json_dbl('play', '$.fieldPositionX') }} as field_x,
        {{ json_dbl('play', '$.fieldPositionY') }} as field_y,
        {{ json_dbl('play', '$.goalPositionX') }} as goal_mouth_x,
        {{ json_dbl('play', '$.goalPositionY') }} as goal_mouth_y,
        {{ json_str('play', '$.text') }} as commentary_text,
        lower({{ json_str('play', '$.text') }}) as t
    from plays
    where {{ json_str('play', '$.type.text') }} in ('{{ shot_types | join("', '") }}')
)

select
    s.match_id || '-' || s.play_id as shot_id,
    s.match_id,
    s.play_id,
    s.sequence,
    s.period,
    s.period = 5 as is_shootout,
    s.clock_seconds,
    s.clock_display,
    tm.espn_team_id,
    s.team_name,
    s.shooter_name,
    case when s.t like '%assisted by%' then s.assister_name end as assister_name,
    s.play_type,
    case
        when s.play_type like 'Goal%' or s.play_type = 'Penalty - Scored' then 'goal'
        when s.play_type in ('Shot On Target', 'Penalty - Saved') then 'saved'
        when s.play_type = 'Shot Blocked' then 'blocked'
        when s.play_type like '%Woodwork' then 'woodwork'
        else 'off_target'
    end as outcome,
    s.play_type like 'Goal%' or s.play_type = 'Penalty - Scored' as is_goal,
    case
        when s.t like '%header%' or s.play_type = 'Goal - Header' then 'head'
        when s.t like '%right footed%' then 'right_foot'
        when s.t like '%left footed%' then 'left_foot'
        else 'other'
    end as body_part,
    case
        when s.play_type like 'Penalty%' or s.t like '%converts the penalty%' then 'penalty'
        when s.play_type = 'Goal - Free-kick' or s.t like '%from a direct free kick%' or s.t like '%from a free kick%'
            then 'direct_free_kick'
        when s.t like '%following a corner%' or s.t like '%from a corner%' then 'corner'
        when s.t like '%fast break%' then 'fast_break'
        when s.t like '%set piece%' then 'set_piece'
        else 'open_play'
    end as situation,
    s.t like '%assisted by%' as is_assisted,
    case
        when s.t like '%with a cross%' then 'cross'
        when s.t like '%with a through ball%' then 'through_ball'
        when s.t like '%with a headed pass%' then 'headed_pass'
        when s.t like '%assisted by%' then 'pass'
    end as assist_type,
    s.play_type = 'Goal - Volley' as is_volley,
    not (s.field_x = 0 and s.field_y = 0) as has_location,
    case when not (s.field_x = 0 and s.field_y = 0) then s.field_x end as field_x,
    case when not (s.field_x = 0 and s.field_y = 0) then s.field_y end as field_y,
    case when not (s.field_x = 0 and s.field_y = 0) then {{ pitch_x_m('100 - 50 * s.field_x', 'opta') }} end as x_m,
    case when not (s.field_x = 0 and s.field_y = 0) then {{ pitch_y_m('100 * s.field_y', 'opta') }} end as y_m,
    s.goal_mouth_x,
    s.goal_mouth_y,
    s.commentary_text
from shots as s
left join {{ ref('slv_espn__teams') }} as tm on tm.team_name = s.team_name
