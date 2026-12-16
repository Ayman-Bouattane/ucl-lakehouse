from types import SimpleNamespace

import databricks.sdk

from ucl.common import warehouse


class _FakeStatements:
    def execute_statement(self, **kwargs):
        cols = [("match_id", "STRING"), ("goals", "INT"), ("xg", "DOUBLE"), ("is_goal", "BOOLEAN"), ("kickoff", "TIMESTAMP")]
        return SimpleNamespace(
            status=SimpleNamespace(error=None),
            statement_id="s1",
            manifest=SimpleNamespace(
                schema=SimpleNamespace(columns=[SimpleNamespace(name=n, type_name=SimpleNamespace(value=t)) for n, t in cols])
            ),
            result=SimpleNamespace(
                data_array=[["70306", "2", "0.25", "true", "2025-05-31T19:00:00Z"], ["0042", "0", "0.1", "false", None]],
                next_chunk_index=None,
            ),
        )


def test_databricks_columns_are_typed_by_schema_not_by_value(monkeypatch):
    monkeypatch.setenv("DATABRICKS_HTTP_PATH", "/sql/1.0/warehouses/abc")
    monkeypatch.setattr(databricks.sdk, "WorkspaceClient", lambda: SimpleNamespace(statement_execution=_FakeStatements()))
    df = warehouse.read_sql("select 1", "prod")
    # Digits in a STRING column stay text (leading zeros kept), as on DuckDB.
    assert df.match_id.tolist() == ["70306", "0042"]
    assert df.goals.tolist() == [2, 0]
    assert df.xg.tolist() == [0.25, 0.1]
    assert df.is_goal.tolist() == [True, False]
    assert df.kickoff.iloc[0] == "2025-05-31T19:00:00Z"
