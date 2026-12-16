-- One row per club in the 2024/25 main stage.
select
    team_key,
    team_name,
    team_code,
    country_code,
    pot,
    uefa_coefficient_2024,
    seeding_note,
    '#' || team_color as team_color_hex,
    espn_team_id
from {{ ref('slv_teams') }}
