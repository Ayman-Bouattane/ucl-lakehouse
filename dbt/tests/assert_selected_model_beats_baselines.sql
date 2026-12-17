{{ config(tags=['ml_output', 'needs_data']) }}
-- The selected model must beat the base-rate baseline on the held-out knockout matches.
-- If a retrain ever loses to "always predict the historical home/draw/away rates", fail.
with ko as (
    select * from {{ ref('ml_sim__evaluation') }} where evaluation_window = 'knockout_holdout'
)
select s.model, s.log_loss, b.log_loss as base_rate_log_loss
from ko as s
cross join ko as b
where s.is_selected and b.model = 'base_rate' and s.log_loss >= b.log_loss
