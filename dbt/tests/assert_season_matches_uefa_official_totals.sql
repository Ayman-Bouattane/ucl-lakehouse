{{ config(tags=['needs_data']) }}
-- UEFA's official 2024/25 totals: 189 matches, 36 clubs, 618 goals (extra time included,
-- shoot-outs excluded). Returns a row (= failure) if the conformed data disagrees.
with totals as (
    select
        count(*) as matches,
        sum(home_score + away_score) as goals,
        count(distinct home_team_key) as clubs
    from {{ ref('slv_matches') }}
)
select * from totals
where matches <> 189 or goals <> 618 or clubs <> 36
