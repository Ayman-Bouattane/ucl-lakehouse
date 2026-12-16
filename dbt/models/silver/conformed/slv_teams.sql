-- Conformed team list: one row per club, keyed by our own team_key, with each source's ID
-- and the 2024 UEFA coefficient (the simulator's prior). Built from the hand-checked seed.
select
    x.team_key,
    x.team_name,
    x.team_code,
    x.country_code,
    cast(x.espn_team_id as {{ dbt.type_string() }}) as espn_team_id,
    x.openfootball_name,
    x.wiki_team_name,
    e.team_color,
    k.pot,
    k.coefficient as uefa_coefficient_2024,
    k.seeding_note
from {{ ref('team_crosswalk') }} as x
left join {{ ref('slv_espn__teams') }} as e on e.espn_team_id = cast(x.espn_team_id as {{ dbt.type_string() }})
left join {{ ref('slv_uefa__club_coefficients') }} as k on k.team_name = x.wiki_team_name
