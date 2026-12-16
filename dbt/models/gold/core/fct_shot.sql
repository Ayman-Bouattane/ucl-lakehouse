-- One row per UCL 2024/25 shot (from ESPN commentary), with team / player keys and geometry.
-- Shooter resolution: match the commentary name to the team's squad for that match, keeping
-- only players who were on the pitch; if two on-pitch players share the name, the shot is
-- flagged ambiguous and player_id stays null (e.g. Shakhtar's two "Pedrinho"s).
with shots as (
    select s.*, t.team_key
    from {{ ref('slv_espn__shots') }} as s
    inner join {{ ref('slv_teams') }} as t on t.espn_team_id = s.espn_team_id
),

candidates as (
    select
        s.shot_id,
        l.espn_athlete_id,
        count(*) over (partition by s.shot_id) as n_candidates
    from shots as s
    inner join {{ ref('slv_espn__lineups') }} as l
        on l.match_id = s.match_id
        and l.espn_team_id = s.espn_team_id
        and l.player_name = s.shooter_name
        and (l.is_starter or l.subbed_in)
),

resolved as (
    select shot_id, max(case when n_candidates = 1 then espn_athlete_id end) as player_id,
        max(n_candidates) as n_candidates
    from candidates
    group by shot_id
)

select
    s.shot_id,
    s.match_id,
    s.team_key,
    case when m.home_team_key = s.team_key then m.away_team_key else m.home_team_key end as opponent_team_key,
    m.home_team_key = s.team_key as is_home,
    r.player_id,
    s.shooter_name as player_name,
    coalesce(r.n_candidates, 0) > 1 as is_shooter_ambiguous,
    s.period,
    s.is_shootout,
    cast(floor(s.clock_seconds / 60) as integer) + 1 as minute,
    s.clock_display,
    s.situation,
    s.body_part,
    s.is_assisted,
    s.assist_type,
    s.assister_name,
    s.outcome,
    s.is_goal,
    s.has_location,
    s.x_m,
    s.y_m,
    {{ shot_distance_m('s.x_m', 's.y_m') }} as distance_m,
    degrees({{ shot_angle_rad('s.x_m', 's.y_m') }}) as angle_deg
from shots as s
inner join {{ ref('slv_matches') }} as m on m.match_id = s.match_id
left join resolved as r on r.shot_id = s.shot_id
