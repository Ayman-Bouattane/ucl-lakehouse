-- Latest ingested snapshot of espn/scoreboard_events. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('espn', 'scoreboard_events') }}
qualify _ingest_date = max(_ingest_date) over ()
