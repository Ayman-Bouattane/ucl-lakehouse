-- One row per team per match with ESPN's box-score stats pivoted into columns.
{% set stats = {
    'possessionPct': 'possession_pct',
    'totalShots': 'shots', 'shotsOnTarget': 'shots_on_target', 'blockedShots': 'shots_blocked',
    'wonCorners': 'corners', 'offsides': 'offsides', 'saves': 'saves',
    'foulsCommitted': 'fouls', 'yellowCards': 'yellow_cards', 'redCards': 'red_cards',
    'penaltyKickGoals': 'penalty_goals', 'penaltyKickShots': 'penalty_attempts',
    'accuratePasses': 'passes_completed', 'totalPasses': 'passes',
    'accurateCrosses': 'crosses_completed', 'totalCrosses': 'crosses',
    'accurateLongBalls': 'long_balls_completed', 'totalLongBalls': 'long_balls',
    'effectiveTackles': 'tackles_won', 'totalTackles': 'tackles',
    'interceptions': 'interceptions',
    'effectiveClearance': 'clearances_effective', 'totalClearance': 'clearances'
} %}

with summaries as (
    select payload as p from {{ ref('brz_espn__match_summary') }}
),

teams as (
    select
        {{ json_str('p', '$.header.id') }} as match_id,
        {{ json_unnest('p', '$.boxscore.teams') }} as t
    from summaries
),

stat_rows as (
    select
        match_id,
        {{ json_str('t', '$.team.id') }} as espn_team_id,
        {{ json_str('t', '$.homeAway') }} as home_away,
        {{ json_unnest('t', '$.statistics') }} as st
    from teams
)

select
    match_id,
    espn_team_id,
    home_away,
    {%- for source_name, column_name in stats.items() %}
    max(case when {{ json_str('st', '$.name') }} = '{{ source_name }}'
        then try_cast({{ json_str('st', '$.displayValue') }} as double) end) as {{ column_name }}{{ ',' if not loop.last }}
    {%- endfor %}
from stat_rows
group by match_id, espn_team_id, home_away
