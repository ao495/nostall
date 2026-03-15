from __future__ import annotations

import json
from pathlib import Path

from no_stall.research import run_memory_ingest_v01 as ingest_mod


class _FakeStore:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.rows = []

    def ensure_schema(self) -> None:
        return

    def upsert_rows(self, rows):
        self.rows = list(rows)
        return len(self.rows)

    def close(self) -> None:
        return


def test_run_memory_ingest_without_duckdb(monkeypatch, tmp_path: Path):
    top_json = tmp_path / "top_research_chains_v01.json"
    top_json.write_text(
        json.dumps(
            {
                "chains": [
                    {
                        "root_task_id": "task_1",
                        "law_id": "law_1",
                        "chain_task_ids": ["task_1"],
                        "task_kinds": ["law_validation"],
                        "research_phases": ["validation"],
                        "chain_score": 0.3,
                        "total_metric_improvement": 0.1,
                        "final_confidence": 0.6,
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(ingest_mod, "DuckDBMemoryStore", _FakeStore)
    result = ingest_mod.run_memory_ingest_v01(
        top_chains_json=str(top_json),
        duckdb_path=str(tmp_path / "memory.duckdb"),
        with_embeddings=False,
    )
    assert result["ok"] is True
    assert result["row_count"] == 1
    assert result["upserted"] == 1
