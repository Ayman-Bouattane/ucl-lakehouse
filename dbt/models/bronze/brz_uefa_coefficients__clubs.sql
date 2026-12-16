-- Latest ingested snapshot of uefa_coefficients/clubs. Older partitions stay on disk (append-only).
select *
from {{ bronze_files('uefa_coefficients', 'clubs') }}
qualify _ingest_date = max(_ingest_date) over ()
