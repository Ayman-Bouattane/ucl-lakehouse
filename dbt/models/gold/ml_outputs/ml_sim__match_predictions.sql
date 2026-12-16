-- Walk-forward 90-minute predictions: every model's forecast for each match from league
-- matchday 2 on, made using only earlier matches. is_selected marks the model used to simulate.
with src as (
    select payload as p from {{ ref('brz_ml_simulator__match_predictions') }}
),

run_info as (
    select {{ json_str('payload', '$.selected_model') }} as selected_model
    from {{ ref('brz_ml_simulator__run_info') }}
)

select
    {{ json_str('p', '$.match_id') }} as match_id,
    {{ json_int('p', '$.round_key') }} as round_key,
    {{ json_str('p', '$.stage_slug') }} as stage_slug,
    {{ json_str('p', '$.model') }} as model,
    {{ json_str('p', '$.model_family') }} as model_family,
    {{ json_str('p', '$.model') }} = r.selected_model as is_selected,
    {{ json_str('p', '$.home_team_key') }} as home_team_key,
    {{ json_str('p', '$.away_team_key') }} as away_team_key,
    {{ json_dbl('p', '$.p_home') }} as p_home,
    {{ json_dbl('p', '$.p_draw') }} as p_draw,
    {{ json_dbl('p', '$.p_away') }} as p_away,
    {{ json_dbl('p', '$.exp_home_goals') }} as exp_home_goals,
    {{ json_dbl('p', '$.exp_away_goals') }} as exp_away_goals,
    {{ json_str('p', '$.actual_result_90') }} as actual_result_90,
    {{ json_dbl('p', '$.log_loss') }} as log_loss,
    {{ json_dbl('p', '$.rps') }} as rps,
    {{ json_dbl('p', '$.brier') }} as brier
from src
cross join run_info as r
