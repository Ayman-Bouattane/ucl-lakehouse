-- One row per player per match: everyone named in the match squad (starters and bench).
with summaries as (
    select payload as p from {{ ref('brz_espn__match_summary') }}
),

rosters as (
    select
        {{ json_str('p', '$.header.id') }} as match_id,
        {{ json_unnest('p', '$.rosters') }} as r
    from summaries
),

players as (
    select
        match_id,
        {{ json_str('r', '$.team.id') }} as espn_team_id,
        {{ json_str('r', '$.homeAway') }} as home_away,
        {{ json_str('r', '$.formation') }} as formation,
        {{ json_unnest('r', '$.roster') }} as pl
    from rosters
)

select
    match_id,
    espn_team_id,
    home_away,
    formation,
    {{ json_str('pl', '$.athlete.id') }} as espn_athlete_id,
    {{ json_str('pl', '$.athlete.displayName') }} as player_name,
    {{ json_int('pl', '$.jersey') }} as jersey_number,
    {{ json_str('pl', '$.position.name') }} as position_name,
    {{ json_str('pl', '$.position.abbreviation') }} as position_code,
    coalesce({{ json_bool('pl', '$.starter') }}, false) as is_starter,
    coalesce({{ json_bool('pl', '$.subbedIn') }}, false) as subbed_in,
    coalesce({{ json_bool('pl', '$.subbedOut') }}, false) as subbed_out,
    {{ json_int('pl', '$.formationPlace') }} as formation_place
from players
