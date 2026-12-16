-- Season totals per player: goals against expected goals (finishing over / under xG).
-- Only shots resolved to a player (shooter not ambiguous) and with a location are counted.
with shots as (
    select * from {{ ref('ml_xg__shot_predictions') }} where player_id is not null
)

select
    s.player_id,
    p.player_name,
    p.team_key,
    p.last_position,
    p.appearances,
    count(*) as shots,
    sum(case when s.is_goal then 1 else 0 end) as goals,
    sum(case when s.is_goal and not s.is_penalty then 1 else 0 end) as np_goals,
    sum(case when s.is_penalty then 1 else 0 end) as penalties,
    sum(s.xg) as xg,
    sum(case when s.is_penalty then 0 else s.xg end) as np_xg,
    sum(case when s.is_goal and not s.is_penalty then 1 else 0 end)
        - sum(case when s.is_penalty then 0 else s.xg end) as np_goals_minus_np_xg,
    avg(case when s.is_penalty then null else s.xg end) as np_xg_per_shot
from shots as s
inner join {{ ref('dim_player') }} as p on p.player_id = s.player_id
group by s.player_id, p.player_name, p.team_key, p.last_position, p.appearances
