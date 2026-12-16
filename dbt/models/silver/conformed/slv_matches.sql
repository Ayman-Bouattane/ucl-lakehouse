-- Conformed match list: ESPN matches with our team keys, reconciled against openfootball.
-- Matching key: date + home team + away team (openfootball dates are local, ESPN kick-offs
-- are UTC; every UCL kick-off is 18:45 or 21:00 CET, so the date is the same).
with espn as (
    select
        m.*,
        h.team_key as home_team_key,
        a.team_key as away_team_key,
        h.openfootball_name as home_of_name,
        a.openfootball_name as away_of_name
    from {{ ref('slv_espn__matches') }} as m
    left join {{ ref('slv_teams') }} as h on h.espn_team_id = m.home_team_id
    left join {{ ref('slv_teams') }} as a on a.espn_team_id = m.away_team_id
)

select
    e.match_id,
    e.kickoff_utc,
    e.match_date,
    e.stage_slug,
    e.stage_name,
    e.stage_order,
    e.leg,
    e.home_team_key,
    e.away_team_key,
    e.home_score,
    e.away_score,
    ls.home_ht,
    ls.away_ht,
    ls.home_score_90,
    ls.away_score_90,
    ls.had_extra_time,
    e.result,
    e.decided_by,
    e.home_shootout_score,
    e.away_shootout_score,
    e.home_advanced,
    e.away_advanced,
    e.venue_name,
    e.venue_city,
    e.attendance,
    o.round as round_name,
    o.source_line_no as openfootball_line_no,
    -- reconciliation flags (asserted by tests)
    o.source_line_no is not null as is_in_openfootball,
    coalesce(o.final_home = e.home_score and o.final_away = e.away_score, false) as score_matches_openfootball,
    coalesce((o.aet_home is not null) = (e.decided_by <> 'regular_time'), false) as extra_time_flag_matches_openfootball,
    ls.home_score_90 + ls.home_et_goals = e.home_score
        and ls.away_score_90 + ls.away_et_goals = e.away_score as linescores_add_up
from espn as e
left join {{ ref('slv_espn__linescores') }} as ls on ls.match_id = e.match_id
left join {{ ref('slv_openfootball__matches') }} as o
    on o.match_date = e.match_date
    and o.home_team_name = e.home_of_name
    and o.away_team_name = e.away_of_name
