-- Latest ingested snapshot of wyscout/matches. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('wyscout', 'matches') }}
qualify _ingest_date = max(_ingest_date) over ()
