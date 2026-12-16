-- One row per competition stage, in play order.
select distinct
    stage_slug,
    stage_name,
    stage_order,
    stage_slug = 'league-phase' as is_league_phase
from {{ ref('slv_matches') }}
