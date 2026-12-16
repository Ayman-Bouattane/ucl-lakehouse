-- At least 99% of UCL shots must resolve to a player (only same-name teammates may not).
select count(*) as shots, sum(case when player_id is null then 1 else 0 end) as unresolved
from {{ ref('fct_shot') }}
having sum(case when player_id is null then 1 else 0 end) > 0.01 * count(*)
