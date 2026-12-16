-- One row per ESPN team that played in the 2024/25 main stage.
with competitors as (
    select {{ json_unnest('payload', '$.competitions[0].competitors') }} as c
    from {{ ref('brz_espn__scoreboard_events') }}
)

select
    {{ json_str('c', '$.team.id') }} as espn_team_id,
    max({{ json_str('c', '$.team.displayName') }}) as team_name,
    max({{ json_str('c', '$.team.shortDisplayName') }}) as team_short_name,
    max({{ json_str('c', '$.team.abbreviation') }}) as team_abbreviation,
    max({{ json_str('c', '$.team.location') }}) as team_location,
    max({{ json_str('c', '$.team.color') }}) as team_color
from competitors
group by 1
