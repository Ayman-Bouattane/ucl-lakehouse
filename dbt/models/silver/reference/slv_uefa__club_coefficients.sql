-- 2024 UEFA club coefficients used to seed the league-phase draw (Wikipedia, CC BY-SA 4.0).
with src as (
    select payload as p, _source_url from {{ ref('brz_uefa_coefficients__clubs') }}
)

select
    {{ json_str('p', '$.wiki_article') }} as wiki_article,
    {{ json_str('p', '$.team_name') }} as team_name,
    {{ json_str('p', '$.country_code') }} as country_code,
    {{ json_int('p', '$.pot') }} as pot,
    {{ json_dbl('p', '$.coefficient') }} as coefficient,
    {{ json_str('p', '$.seeding_note') }} as seeding_note,
    {{ json_int('p', '$.wiki_revid') }} as wiki_revid,
    _source_url as source_url
from src
