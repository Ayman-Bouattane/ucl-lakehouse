-- One row per player per match squad, with ESPN counting stats.
select
    l.match_id,
    l.espn_athlete_id as player_id,
    t.team_key,
    l.home_away = 'home' as is_home,
    l.position_name,
    l.formation,
    l.is_starter,
    l.subbed_in,
    l.subbed_out,
    l.is_starter or l.subbed_in as appeared,
    s.goals,
    s.assists,
    s.shots,
    s.shots_on_target,
    s.fouls_committed,
    s.fouls_suffered,
    s.yellow_cards,
    s.red_cards,
    s.own_goals,
    s.saves,
    s.goals_conceded
from {{ ref('slv_espn__lineups') }} as l
inner join {{ ref('slv_teams') }} as t on t.espn_team_id = l.espn_team_id
left join {{ ref('slv_espn__player_match_stats') }} as s
    on s.match_id = l.match_id and s.espn_athlete_id = l.espn_athlete_id
