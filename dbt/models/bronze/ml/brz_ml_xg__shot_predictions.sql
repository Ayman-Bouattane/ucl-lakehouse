-- xG model output (shot_predictions), written by ucl.ml.xg_model: model outputs re-enter the lakehouse
-- through bronze like any other source. Latest snapshot only.
select *
from {{ bronze_files('ml_xg', 'shot_predictions') }}
qualify _ingest_date = max(_ingest_date) over ()
