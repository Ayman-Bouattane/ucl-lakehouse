-- Team strength from the fitted Dixon-Coles model at each snapshot (log-scale goal rates:
-- attack = goals scored above average, defence = goals prevented, overall = attack + defence).
with src as (
    select payload as p from {{ ref('brz_ml_simulator__team_ratings') }}
)

select
    {{ json_str('p', '$.snapshot') }} as snapshot,
    {{ json_str('p', '$.team_key') }} as team_key,
    {{ json_str('p', '$.model') }} as model,
    {{ json_dbl('p', '$.ridge') }} as ridge,
    {{ json_dbl('p', '$.attack') }} as attack,
    {{ json_dbl('p', '$.defence') }} as defence,
    {{ json_dbl('p', '$.overall') }} as overall
from src
