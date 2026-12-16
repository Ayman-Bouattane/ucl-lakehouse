-- One row per UCL 2024/25 match (ESPN scoreboard). Scores include extra time, not shoot-outs.
with events as (
    select payload as p from {{ ref('brz_espn__scoreboard_events') }}
),

competitors as (
    select
        {{ json_str('p', '$.id') }} as match_id,
        {{ json_unnest('p', '$.competitions[0].competitors') }} as c
    from events
),

sides as (
    select
        match_id,
        max(case when {{ json_str('c', '$.homeAway') }} = 'home' then {{ json_str('c', '$.team.id') }} end) as home_team_id,
        max(case when {{ json_str('c', '$.homeAway') }} = 'away' then {{ json_str('c', '$.team.id') }} end) as away_team_id,
        max(case when {{ json_str('c', '$.homeAway') }} = 'home' then {{ json_int('c', '$.score') }} end) as home_score,
        max(case when {{ json_str('c', '$.homeAway') }} = 'away' then {{ json_int('c', '$.score') }} end) as away_score,
        max(case when {{ json_str('c', '$.homeAway') }} = 'home' then {{ json_int('c', '$.shootoutScore') }} end) as home_shootout_score,
        max(case when {{ json_str('c', '$.homeAway') }} = 'away' then {{ json_int('c', '$.shootoutScore') }} end) as away_shootout_score,
        max(case when {{ json_str('c', '$.homeAway') }} = 'home' then {{ json_bool('c', '$.advance') }} end) as home_advanced,
        max(case when {{ json_str('c', '$.homeAway') }} = 'away' then {{ json_bool('c', '$.advance') }} end) as away_advanced
    from competitors
    group by match_id
),

matches as (
    select
        {{ json_str('p', '$.id') }} as match_id,
        {{ iso_to_utc(json_str('p', '$.date')) }} as kickoff_utc,
        {{ json_str('p', '$.season.slug') }} as stage_slug,
        {{ json_int('p', '$.competitions[0].leg.value') }} as leg,
        {{ json_str('p', '$.status.type.name') }} as status,
        {{ json_str('p', '$.competitions[0].venue.fullName') }} as venue_name,
        {{ json_str('p', '$.competitions[0].venue.address.city') }} as venue_city,
        {{ json_int('p', '$.competitions[0].attendance') }} as attendance
    from events
)

select
    m.match_id,
    m.kickoff_utc,
    cast(m.kickoff_utc as date) as match_date,
    m.stage_slug,
    case m.stage_slug
        when 'league-phase' then 'League phase'
        when 'knockout-round-playoffs' then 'Knockout play-offs'
        when 'round-of-16' then 'Round of 16'
        when 'quarterfinals' then 'Quarter-finals'
        when 'semifinals' then 'Semi-finals'
        when 'final' then 'Final'
    end as stage_name,
    case m.stage_slug
        when 'league-phase' then 1
        when 'knockout-round-playoffs' then 2
        when 'round-of-16' then 3
        when 'quarterfinals' then 4
        when 'semifinals' then 5
        when 'final' then 6
    end as stage_order,
    m.leg,
    s.home_team_id,
    s.away_team_id,
    s.home_score,
    s.away_score,
    case m.status
        when 'STATUS_FULL_TIME' then 'regular_time'
        when 'STATUS_FINAL_AET' then 'extra_time'
        when 'STATUS_FINAL_PEN' then 'penalties'
    end as decided_by,
    s.home_shootout_score,
    s.away_shootout_score,
    case
        when s.home_score > s.away_score then 'home'
        when s.home_score < s.away_score then 'away'
        else 'draw'
    end as result,
    s.home_advanced,
    s.away_advanced,
    m.venue_name,
    m.venue_city,
    m.attendance
from matches as m
inner join sides as s on s.match_id = m.match_id
