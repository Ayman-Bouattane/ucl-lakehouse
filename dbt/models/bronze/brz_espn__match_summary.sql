-- Latest ingested snapshot of espn/match_summary. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('espn', 'match_summary') }}
qualify _ingest_date = max(_ingest_date) over ()
