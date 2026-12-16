-- Latest ingested snapshot of statsbomb/shots. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('statsbomb', 'shots') }}
qualify _ingest_date = max(_ingest_date) over ()
