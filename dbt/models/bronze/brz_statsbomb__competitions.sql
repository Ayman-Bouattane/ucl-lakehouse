-- Latest ingested snapshot of statsbomb/competitions. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('statsbomb', 'competitions') }}
qualify _ingest_date = max(_ingest_date) over ()
