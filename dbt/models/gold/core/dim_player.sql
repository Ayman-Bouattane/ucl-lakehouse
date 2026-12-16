-- One row per player who was named in at least one match squad.
-- Team and position = the ones from the player's most recent squad.
with squads as (
    select
        l.espn_athlete_id,
        l.player_name,
        l.position_name,
        t.team_key,
        m.kickoff_utc,
        l.is_starter or l.subbed_in as appeared,
        row_number() over (partition by l.espn_athlete_id order by m.kickoff_utc desc) as recency
    from {{ ref('slv_espn__lineups') }} as l
    inner join {{ ref('slv_matches') }} as m on m.match_id = l.match_id
    inner join {{ ref('slv_teams') }} as t on t.espn_team_id = l.espn_team_id
)

select
    espn_athlete_id as player_id,
    max(case when recency = 1 then player_name end) as player_name,
    max(case when recency = 1 then team_key end) as team_key,
    max(case when recency = 1 then position_name end) as last_position,
    count(*) as squads_named,
    sum(case when appeared then 1 else 0 end) as appearances
from squads
group by espn_athlete_id
