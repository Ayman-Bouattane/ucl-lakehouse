-- Goals per period for every match (ESPN header line scores): 1st half, 2nd half and,
-- when played, the two halves of extra time. Gives exact half-time and 90-minute scores.
with summaries as (
    select payload as p from {{ ref('brz_espn__match_summary') }}
),

competitors as (
    select
        {{ json_str('p', '$.header.id') }} as match_id,
        {{ json_unnest('p', '$.header.competitions[0].competitors') }} as c
    from summaries
),

sides as (
    select
        match_id,
        {{ json_str('c', '$.homeAway') }} as home_away,
        {{ json_int('c', '$.linescores[0].displayValue') }} as p1,
        {{ json_int('c', '$.linescores[1].displayValue') }} as p2,
        {{ json_int('c', '$.linescores[2].displayValue') }} as p3,
        {{ json_int('c', '$.linescores[3].displayValue') }} as p4
    from competitors
)

select
    match_id,
    max(case when home_away = 'home' then p1 end) as home_ht,
    max(case when home_away = 'away' then p1 end) as away_ht,
    max(case when home_away = 'home' then p1 + p2 end) as home_score_90,
    max(case when home_away = 'away' then p1 + p2 end) as away_score_90,
    max(case when home_away = 'home' then coalesce(p3, 0) + coalesce(p4, 0) end) as home_et_goals,
    max(case when home_away = 'away' then coalesce(p3, 0) + coalesce(p4, 0) end) as away_et_goals,
    max(case when p3 is not null then 1 else 0 end) = 1 as had_extra_time
from sides
group by match_id
