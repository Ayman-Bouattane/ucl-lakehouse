{{ config(tags=['needs_data']) }}
-- Commentary-parsed shots must cover at least 95% of ESPN's box-score shot totals
-- (measured 2026-12-16: 4,758 of 4,964 = 95.9%; one match has no commentary at all).
with commentary as (
    select count(*) as n from {{ ref('slv_espn__shots') }} where not is_shootout
),
box as (
    select sum(shots) as n from {{ ref('slv_espn__team_match_stats') }}
)
select c.n as commentary_shots, b.n as boxscore_shots
from commentary as c cross join box as b
where c.n < 0.95 * b.n
