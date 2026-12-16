-- Latest ingested snapshot of statsbomb/matches. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('statsbomb', 'matches') }}
qualify _ingest_date = max(_ingest_date) over ()
