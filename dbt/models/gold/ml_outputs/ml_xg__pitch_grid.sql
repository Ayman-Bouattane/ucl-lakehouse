-- The selected model's xG for a non-penalty shot from each 1 m cell of the attacking half
-- (cell centres, attacked goal at x = 105), by foot and by header: the xG map.
select
    {{ json_dbl('payload', '$.x_m') }} as x_m,
    {{ json_dbl('payload', '$.y_m') }} as y_m,
    {{ json_bool('payload', '$.is_header') }} as is_header,
    {{ json_dbl('payload', '$.xg') }} as xg
from {{ ref('brz_ml_xg__pitch_grid') }}
