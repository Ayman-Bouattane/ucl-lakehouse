{{ config(tags=['ml_output', 'needs_data']) }}
-- Guards on the selected xG model, on every evaluation set:
--   1. it beats the base rate (penalty / non-penalty conversion) on log loss;
--   2. its total xG is within 15% of the goals actually scored. A coordinate-conversion bug
--      breaks this first: before the pitch-landmark fix, UCL 2024/25 summed to 0.80x goals.
with e as (select * from {{ ref('ml_xg__evaluation') }})

select s.dataset, s.model, s.log_loss, b.log_loss as base_rate_log_loss, s.xg_goal_ratio
from e as s
inner join e as b on b.dataset = s.dataset and b.model = 'base_rate'
where s.is_selected
  and (s.log_loss >= b.log_loss or s.xg_goal_ratio not between 0.85 and 1.15)
