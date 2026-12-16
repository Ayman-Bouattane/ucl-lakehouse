-- One row per player per match with ESPN's per-player counting stats pivoted into columns.
{% set stats = {
    'appearances': 'appearances', 'subIns': 'sub_ins',
    'totalGoals': 'goals', 'goalAssists': 'assists',
    'totalShots': 'shots', 'shotsOnTarget': 'shots_on_target',
    'foulsCommitted': 'fouls_committed', 'foulsSuffered': 'fouls_suffered',
    'yellowCards': 'yellow_cards', 'redCards': 'red_cards', 'ownGoals': 'own_goals',
    'saves': 'saves', 'shotsFaced': 'shots_faced', 'goalsConceded': 'goals_conceded'
} %}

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
        {{ json_unnest('r', '$.roster') }} as pl
    from rosters
),

stat_rows as (
    select
        match_id,
        espn_team_id,
        {{ json_str('pl', '$.athlete.id') }} as espn_athlete_id,
        {{ json_unnest('pl', '$.stats') }} as st
    from players
)

select
    match_id,
    espn_team_id,
    espn_athlete_id,
    {%- for source_name, column_name in stats.items() %}
    cast(max(case when {{ json_str('st', '$.name') }} = '{{ source_name }}' then {{ json_dbl('st', '$.value') }} end) as integer)
        as {{ column_name }}{{ ',' if not loop.last }}
    {%- endfor %}
from stat_rows
group by match_id, espn_team_id, espn_athlete_id
