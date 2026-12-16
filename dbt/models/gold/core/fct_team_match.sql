-- One row per team per match (two per match): the team's view of the game.
-- points follow league-phase rules (3/1/0) and are null for knockout matches.
with sides as (
    select match_id, kickoff_utc, stage_slug, leg, decided_by,
        home_team_key as team_key, away_team_key as opponent_team_key, true as is_home,
        home_score as goals_for, away_score as goals_against, home_advanced as advanced
    from {{ ref('slv_matches') }}
    union all
    select match_id, kickoff_utc, stage_slug, leg, decided_by,
        away_team_key, home_team_key, false,
        away_score, home_score, away_advanced
    from {{ ref('slv_matches') }}
),

box as (
    select b.*, t.team_key
    from {{ ref('slv_espn__team_match_stats') }} as b
    inner join {{ ref('slv_teams') }} as t on t.espn_team_id = b.espn_team_id
),

shots as (
    select
        match_id,
        team_key,
        count(*) as shots_logged,
        sum(case when has_location then 1 else 0 end) as shots_with_location
    from {{ ref('fct_shot') }}
    where not is_shootout
    group by match_id, team_key
)

select
    s.match_id,
    s.team_key,
    s.opponent_team_key,
    s.kickoff_utc,
    s.stage_slug,
    s.leg,
    s.is_home,
    s.goals_for,
    s.goals_against,
    s.goals_for - s.goals_against as goal_difference,
    case
        when s.goals_for > s.goals_against then 'W'
        when s.goals_for < s.goals_against then 'L'
        else 'D'
    end as result,
    case
        when s.stage_slug <> 'league-phase' then null
        when s.goals_for > s.goals_against then 3
        when s.goals_for = s.goals_against then 1
        else 0
    end as points,
    s.decided_by,
    s.advanced,
    b.possession_pct,
    b.shots,
    b.shots_on_target,
    b.corners,
    b.passes,
    b.passes_completed,
    b.tackles,
    b.interceptions,
    b.fouls,
    b.yellow_cards,
    b.red_cards,
    sh.shots_logged,
    sh.shots_with_location
from sides as s
left join box as b on b.match_id = s.match_id and b.team_key = s.team_key
left join shots as sh on sh.match_id = s.match_id and sh.team_key = s.team_key
