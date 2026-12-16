-- openfootball's public-domain record of every 2024/25 match, typed.
-- final_home/final_away = score after extra time when there was any.
with src as (
    select payload as p from {{ ref('brz_openfootball__matches') }}
)

select
    {{ json_int('p', '$.line_no') }} as source_line_no,
    cast({{ json_str('p', '$.date') }} as date) as match_date,
    {{ json_str('p', '$.kickoff_local') }} as kickoff_local,
    {{ json_str('p', '$.stage') }} as stage,
    {{ json_str('p', '$.round') }} as round,
    {{ json_str('p', '$.home_team') }} as home_team_name,
    {{ json_str('p', '$.home_country') }} as home_country_code,
    {{ json_str('p', '$.away_team') }} as away_team_name,
    {{ json_str('p', '$.away_country') }} as away_country_code,
    {{ json_int('p', '$.ht_home') }} as ht_home,
    {{ json_int('p', '$.ht_away') }} as ht_away,
    {{ json_int('p', '$.ft_home') }} as ft_home,
    {{ json_int('p', '$.ft_away') }} as ft_away,
    {{ json_int('p', '$.aet_home') }} as aet_home,
    {{ json_int('p', '$.aet_away') }} as aet_away,
    {{ json_int('p', '$.pen_home') }} as pen_home,
    {{ json_int('p', '$.pen_away') }} as pen_away,
    coalesce({{ json_int('p', '$.aet_home') }}, {{ json_int('p', '$.ft_home') }}) as final_home,
    coalesce({{ json_int('p', '$.aet_away') }}, {{ json_int('p', '$.ft_away') }}) as final_away,
    {{ json_str('p', '$.score_text') }} as score_text
from src
