-- One row per match.
select
    m.match_id,
    m.kickoff_utc,
    m.match_date,
    m.stage_slug,
    m.round_name,
    m.leg,
    -- evaluation unit for walk-forward forecasting: league matchday, or knockout stage + leg
    s.stage_order * 10 + case
        when m.stage_slug = 'league-phase' then cast(replace(m.round_name, 'Matchday ', '') as integer)
        else coalesce(m.leg, 1)
    end as round_key,
    m.home_team_key,
    m.away_team_key,
    m.home_score,
    m.away_score,
    m.home_score + m.away_score as total_goals,
    m.home_ht,
    m.away_ht,
    m.home_score_90,
    m.away_score_90,
    case
        when m.home_score_90 > m.away_score_90 then 'home'
        when m.home_score_90 < m.away_score_90 then 'away'
        else 'draw'
    end as result_90,
    m.had_extra_time,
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
inner join {{ ref('dim_stage') }} as s on s.stage_slug = m.stage_slug
