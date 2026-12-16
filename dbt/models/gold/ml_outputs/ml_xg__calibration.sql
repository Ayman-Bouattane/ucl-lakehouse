-- Reliability curve data: 10 equal-count bins of predicted xG per model and evaluation set,
-- mean prediction against the observed goal rate (a calibrated model sits on the diagonal).
select
    {{ json_str('payload', '$.model') }} as model,
    {{ json_str('payload', '$.dataset') }} as dataset,
    {{ json_int('payload', '$.bin') }} as bin,
    {{ json_int('payload', '$.n_shots') }} as n_shots,
    {{ json_dbl('payload', '$.mean_xg') }} as mean_xg,
    {{ json_dbl('payload', '$.goal_rate') }} as goal_rate
from {{ ref('brz_ml_xg__calibration') }}
