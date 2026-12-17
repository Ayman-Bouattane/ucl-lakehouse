{{ config(tags=['ml_output', 'needs_data']) }}
-- In every snapshot exactly 16 teams reach the R16, 8 the QF, 4 the SF, 2 the final and 1 wins.
select snapshot
from {{ ref('ml_sim__round_probabilities') }}
group by snapshot
having abs(sum(p_reach_r16) - 16) > 0.01
    or abs(sum(p_reach_qf) - 8) > 0.01
    or abs(sum(p_reach_sf) - 4) > 0.01
    or abs(sum(p_reach_final) - 2) > 0.01
    or abs(sum(p_champion) - 1) > 0.01
