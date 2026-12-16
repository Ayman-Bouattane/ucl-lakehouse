-- Tournament simulator output (round_probabilities), written by ucl.ml.simulator: model outputs re-enter the
-- lakehouse through bronze like any other source. Latest snapshot only.
select *
from {{ bronze_files('ml_simulator', 'round_probabilities') }}
qualify _ingest_date = max(_ingest_date) over ()
