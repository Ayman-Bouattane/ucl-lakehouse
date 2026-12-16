-- One row per match.
select
    m.match_id,
    m.kickoff_utc,
    m.match_date,
    m.stage_slug,
    m.leg,
    m.home_team_key,
    m.away_team_key,
    m.home_score,
    m.away_score,
    m.home_score + m.away_score as total_goals,
    m.ht_home,
    m.ht_away,
    m.result,
    m.decided_by,
    m.home_shootout_score,
    m.away_shootout_score,
    case
        when m.home_advanced then m.home_team_key
        when m.away_advanced then m.away_team_key
    end as advancing_team_key,
    m.venue_name,
    m.venue_city,
    m.attendance
from {{ ref('slv_matches') }} as m
