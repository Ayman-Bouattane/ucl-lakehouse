-- Latest ingested snapshot of openfootball/matches. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('openfootball', 'matches') }}
qualify _ingest_date = max(_ingest_date) over ()
