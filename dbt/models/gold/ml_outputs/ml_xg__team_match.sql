-- Expected goals for and against, per team per match (grain of fct_team_match).
-- np_ = non-penalty. Includes extra time, excludes shoot-outs. has_shot_data is false (and xG
-- null, not 0) for 3 matches: Feyenoord v Inter (2025-03-05) has no ESPN commentary, and
-- PSV v Brest / Shakhtar v Bayern (2024-12-10) have shots logged without any location.
with by_team as (
    select
        match_id,
        team_key,
        count(*) as shots_with_xg,
        sum(xg) as xg,
        sum(case when is_penalty then 0 else xg end) as np_xg,
        sum(case when is_goal and not is_penalty then 1 else 0 end) as np_shot_goals
    from {{ ref('ml_xg__shot_predictions') }}
    group by match_id, team_key
),

covered as (
    select distinct match_id from {{ ref('ml_xg__shot_predictions') }}
)

select
    tm.match_id,
    tm.team_key,
    tm.opponent_team_key,
    tm.kickoff_utc,
    tm.stage_slug,
    tm.is_home,
    tm.goals_for,
    tm.goals_against,
    c.match_id is not null as has_shot_data,
    case when c.match_id is not null then coalesce(f.shots_with_xg, 0) end as shots_with_xg,
    case when c.match_id is not null then coalesce(f.xg, 0) end as xg,
    case when c.match_id is not null then coalesce(f.np_xg, 0) end as np_xg,
    case when c.match_id is not null then coalesce(f.np_shot_goals, 0) end as np_goals,
    case when c.match_id is not null then coalesce(a.shots_with_xg, 0) end as shots_with_xg_against,
    case when c.match_id is not null then coalesce(a.xg, 0) end as xg_against,
    case when c.match_id is not null then coalesce(a.np_xg, 0) end as np_xg_against
from {{ ref('fct_team_match') }} as tm
left join covered as c on c.match_id = tm.match_id
left join by_team as f on f.match_id = tm.match_id and f.team_key = tm.team_key
left join by_team as a on a.match_id = tm.match_id and a.team_key = tm.opponent_team_key
