-- Probability of reaching each round, per team, at six points of the season
-- (10,000 Monte Carlo simulations each). Pre-season adds league-phase expectations.
with src as (
    select payload as p from {{ ref('brz_ml_simulator__round_probabilities') }}
)

select
    {{ json_str('p', '$.snapshot') }} as snapshot,
    case {{ json_str('p', '$.snapshot') }}
        when 'pre_season' then 1
        when 'after_league_phase' then 2
        when 'before_round_of_16' then 3
        when 'before_quarterfinals' then 4
        when 'before_semifinals' then 5
        when 'before_final' then 6
    end as snapshot_order,
    {{ json_str('p', '$.team_key') }} as team_key,
    {{ json_dbl('p', '$.p_top8') }} as p_top8,
    {{ json_dbl('p', '$.p_knockout') }} as p_knockout,
    {{ json_dbl('p', '$.exp_league_points') }} as exp_league_points,
    {{ json_dbl('p', '$.mean_league_rank') }} as mean_league_rank,
    {{ json_dbl('p', '$.p_reach_r16') }} as p_reach_r16,
    {{ json_dbl('p', '$.p_reach_qf') }} as p_reach_qf,
    {{ json_dbl('p', '$.p_reach_sf') }} as p_reach_sf,
    {{ json_dbl('p', '$.p_reach_final') }} as p_reach_final,
    {{ json_dbl('p', '$.p_champion') }} as p_champion,
    {{ json_int('p', '$.n_sims') }} as n_sims
from src
