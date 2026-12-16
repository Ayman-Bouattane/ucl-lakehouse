-- Latest ingested snapshot of wyscout/tags. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('wyscout', 'tags') }}
qualify _ingest_date = max(_ingest_date) over ()
