-- Every UCL 2024/25 shot that has a location, with its expected goals (xG) from the selected
-- model (ucl.ml.xg_model: trained on StatsBomb, features = distance, angle, header, penalty).
-- Shoot-out kicks and the 3.6% of shots ESPN logs without a location have no xG.
with preds as (
    select
        {{ json_str('payload', '$.shot_id') }} as shot_id,
        {{ json_str('payload', '$.model') }} as xg_model,
        {{ json_dbl('payload', '$.xg') }} as xg,
        {{ json_dbl('payload', '$.xg_logistic') }} as xg_logistic
    from {{ ref('brz_ml_xg__shot_predictions') }}
)

select
    s.shot_id,
    s.match_id,
    s.team_key,
    s.opponent_team_key,
    s.is_home,
    s.player_id,
    s.player_name,
    s.period,
    s.minute,
    s.situation,
    s.body_part,
    s.situation = 'penalty' as is_penalty,
    s.outcome,
    s.is_goal,
    s.x_m,
    s.y_m,
    s.distance_m,
    s.angle_deg,
    p.xg,
    p.xg_logistic,
    p.xg_model
from {{ ref('fct_shot') }} as s
inner join preds as p on p.shot_id = s.shot_id
