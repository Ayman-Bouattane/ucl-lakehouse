-- xG model scores per model and evaluation set (lower is better except roc_auc):
--   statsbomb_cv      5-fold cross-validation grouped by match; statsbomb_provider = StatsBomb's
--                     own xG on the same shots; gbm_full = ablation with situation + assisted
--   wyscout_transfer  trained on StatsBomb, scored on Wyscout 2017/18
--   ucl_2024_25       trained on StatsBomb, scored on the UCL 2024/25 shots (ESPN)
select
    {{ json_str('payload', '$.model') }} as model,
    {{ json_str('payload', '$.dataset') }} as dataset,
    {{ json_bool('payload', '$.is_selected') }} as is_selected,
    {{ json_int('payload', '$.n_shots') }} as n_shots,
    {{ json_int('payload', '$.goals') }} as goals,
    {{ json_dbl('payload', '$.sum_xg') }} as sum_xg,
    {{ json_dbl('payload', '$.sum_xg') }} / {{ json_int('payload', '$.goals') }} as xg_goal_ratio,
    {{ json_dbl('payload', '$.log_loss') }} as log_loss,
    {{ json_dbl('payload', '$.brier') }} as brier,
    {{ json_dbl('payload', '$.roc_auc') }} as roc_auc,
    {{ json_dbl('payload', '$.ece') }} as ece
from {{ ref('brz_ml_xg__evaluation') }}
