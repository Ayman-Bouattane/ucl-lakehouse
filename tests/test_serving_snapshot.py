import json

import duckdb
import pytest

from ucl.serving import snapshot


@pytest.fixture
def warehouse(tmp_path):
    path = tmp_path / "ucl.duckdb"
    with duckdb.connect(str(path)) as con:
        con.execute("create schema ucl_gold")
        con.execute("create table ucl_gold.fct_match as select range::varchar as match_id, range as goals from range(5)")
        # sum() of integers is HUGEINT in DuckDB
        con.execute("create table ucl_gold.team_totals as select 'psg' as team_key, sum(range) as goals from range(4)")
        con.execute("create table ucl_gold.ml_xg__train_statsbomb as select 1 as shot_id")
        con.execute("create view ucl_gold.some_view as select 1 as x")
    return path


def test_snapshot_copies_gold_reporting_tables(warehouse, tmp_path):
    target = tmp_path / "serving" / "ucl_serving.duckdb"
    result = snapshot.run(warehouse, target)

    assert result["tables"] == {"fct_match": 5, "team_totals": 1}
    assert not target.with_name(target.name + ".tmp").exists()
    with duckdb.connect(str(target), read_only=True) as con:
        tables = {t for (t,) in con.execute("select table_name from information_schema.tables where table_schema = 'ucl_gold'").fetchall()}
        assert tables == {"fct_match", "team_totals"}  # feature table and views left out
        dtype = con.execute(
            "select data_type from information_schema.columns where table_name = 'team_totals' and column_name = 'goals'"
        ).fetchone()[0]
        assert dtype == "BIGINT"
        info = con.execute("select n_tables, row_counts from serving_meta.snapshot_info").fetchone()
        assert info[0] == 2 and json.loads(info[1]) == {"fct_match": 5, "team_totals": 1}


def test_snapshot_replaces_previous_file(warehouse, tmp_path):
    target = tmp_path / "ucl_serving.duckdb"
    snapshot.run(warehouse, target)
    with duckdb.connect(str(warehouse)) as con:
        con.execute("insert into ucl_gold.fct_match values ('99', 1)")
    assert snapshot.run(warehouse, target)["tables"]["fct_match"] == 6


def test_snapshot_refuses_empty_gold(tmp_path):
    empty = tmp_path / "empty.duckdb"
    duckdb.connect(str(empty)).close()
    with pytest.raises(Exception):
        snapshot.run(empty, tmp_path / "out.duckdb")
