-- One row per knockout tie: the two legs (or the single final), aggregate score and winner.
-- team_a = the team at home in the deciding (last) match, i.e. the higher seed.
with ko as (
    select *,
        least(home_team_key, away_team_key) || '|' || greatest(home_team_key, away_team_key) as pair_key
    from {{ ref('fct_match') }}
    where stage_slug <> 'league-phase'
),

ordered as (
    select *,
        row_number() over (partition by stage_slug, pair_key order by kickoff_utc desc) as legs_from_end,
        count(*) over (partition by stage_slug, pair_key) as n_legs
    from ko
),

deciding as (
    select * from ordered where legs_from_end = 1
),

aggregated as (
    select
        d.stage_slug || ':' || d.pair_key as tie_id,
        d.stage_slug,
        d.n_legs,
        d.home_team_key as team_a_key,
        d.away_team_key as team_b_key,
        sum(case when o.home_team_key = d.home_team_key then o.home_score else o.away_score end) as team_a_aggregate,
        sum(case when o.home_team_key = d.away_team_key then o.home_score else o.away_score end) as team_b_aggregate,
        max(d.decided_by) as decided_by,
        max(d.advancing_team_key) as advancing_team_key,
        max(d.home_shootout_score) as team_a_shootout,
        max(d.away_shootout_score) as team_b_shootout,
        max(case when o.legs_from_end = d.n_legs then o.match_id end) as first_match_id,
        max(d.match_id) as deciding_match_id
    from deciding as d
    inner join ordered as o on o.stage_slug = d.stage_slug and o.pair_key = d.pair_key
    group by d.stage_slug, d.pair_key, d.n_legs, d.home_team_key, d.away_team_key
)

-- ESPN only sets "advance" when there is a next round, so the final's winner comes from
-- the score (then the shoot-out).
select
    tie_id,
    stage_slug,
    n_legs,
    team_a_key,
    team_b_key,
    team_a_aggregate,
    team_b_aggregate,
    decided_by,
    team_a_shootout,
    team_b_shootout,
    coalesce(
        advancing_team_key,
        case
            when team_a_aggregate > team_b_aggregate then team_a_key
            when team_a_aggregate < team_b_aggregate then team_b_key
            when team_a_shootout > team_b_shootout then team_a_key
            when team_a_shootout < team_b_shootout then team_b_key
        end
    ) as winner_team_key,
    first_match_id,
    deciding_match_id
from aggregated
