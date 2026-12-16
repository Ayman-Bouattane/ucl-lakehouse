-- Latest ingested snapshot of wyscout/competitions. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('wyscout', 'competitions') }}
qualify _ingest_date = max(_ingest_date) over ()
