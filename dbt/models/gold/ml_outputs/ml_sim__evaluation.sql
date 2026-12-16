-- Mean forecast scores per model: league matchdays 2-8 (used to tune shrinkage) and the
-- 45 knockout matches (held out). Lower is better for all three.
with src as (
    select payload as p from {{ ref('brz_ml_simulator__evaluation') }}
),

run_info as (
    select {{ json_str('payload', '$.selected_model') }} as selected_model
    from {{ ref('brz_ml_simulator__run_info') }}
)

select
    {{ json_str('p', '$.model') }} as model,
    {{ json_str('p', '$.model_family') }} as model_family,
    {{ json_dbl('p', '$.ridge') }} as ridge,
    {{ json_str('p', '$.model') }} = r.selected_model as is_selected,
    {{ json_str('p', '$.window') }} as evaluation_window,
    {{ json_int('p', '$.n_matches') }} as n_matches,
    {{ json_dbl('p', '$.log_loss') }} as log_loss,
    {{ json_dbl('p', '$.rps') }} as rps,
    {{ json_dbl('p', '$.brier') }} as brier
from src
cross join run_info as r
