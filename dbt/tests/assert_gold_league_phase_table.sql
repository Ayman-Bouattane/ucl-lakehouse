{{ config(tags=['needs_data']) }}
-- Known truths of the 2024/25 league phase: 144 matches, 618 season goals in the
-- team-match fact, and Liverpool top of the table on 21 points (7 wins, 1 defeat).
with league as (
    select team_key, sum(points) as pts
    from {{ ref('fct_team_match') }}
    where stage_slug = 'league-phase'
    group by team_key
),
leader as (
    select team_key, pts from league order by pts desc limit 1
),
checks as (
    select
        (select count(distinct match_id) from {{ ref('fct_team_match') }} where stage_slug = 'league-phase') as league_matches,
        (select sum(goals_for) from {{ ref('fct_team_match') }}) as season_goals,
        (select team_key from leader) as leader_key,
        (select pts from leader) as leader_points
)
select * from checks
where league_matches <> 144 or season_goals <> 618 or leader_key <> 'liverpool' or leader_points <> 21
