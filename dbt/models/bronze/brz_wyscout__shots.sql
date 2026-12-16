-- Latest ingested snapshot of wyscout/shots. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('wyscout', 'shots') }}
qualify _ingest_date = max(_ingest_date) over ()
