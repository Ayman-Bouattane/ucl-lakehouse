-- Latest ingested snapshot of wyscout/teams. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('wyscout', 'teams') }}
qualify _ingest_date = max(_ingest_date) over ()
