{{ config(tags=['needs_data']) }}
-- 2024/25 knockout bracket: 8 play-off ties, 8 R16, 4 QF, 2 SF, 1 final; every two-legged tie
-- has exactly 2 legs, the winner is one of the two teams, and PSG won the final.
with t as (select * from {{ ref('fct_knockout_tie') }})
select 'counts' as failed_check
where (select count(*) from t) <> 23
   or (select count(*) from t where stage_slug = 'knockout-round-playoffs') <> 8
   or (select count(*) from t where stage_slug = 'final') <> 1
union all
select 'legs' from t where (stage_slug = 'final' and n_legs <> 1) or (stage_slug <> 'final' and n_legs <> 2)
union all
select 'winner' from t where winner_team_key not in (team_a_key, team_b_key)
union all
select 'champion' from t where stage_slug = 'final' and winner_team_key <> 'paris-saint-germain'
