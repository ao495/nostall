from __future__ import annotations

from no_stall.research.memory_engine_v01 import (
    build_memory_rows_from_top_chains,
    chain_to_memory_text,
)


def test_chain_to_memory_text_contains_core_fields():
    chain = {
        "chain_task_ids": ["task_1", "task_2"],
        "law_id": "law_1",
        "task_kinds": ["mutation_variance_test", "law_validation"],
        "research_phases": ["exploration", "validation"],
        "total_metric_improvement": 0.14,
        "final_confidence": 0.71,
        "chain_score": 0.42,
    }
    text = chain_to_memory_text(chain)
    assert "task_1 -> task_2 -> law_1" in text
    assert "improvement=0.140000" in text
    assert "confidence=0.710000" in text
    assert "score=0.420000" in text


def test_build_memory_rows_from_top_chains():
    payload = {
        "chains": [
            {
                "root_task_id": "task_100",
                "law_id": "law_fixture_001",
                "research_phases": ["exploration", "validation"],
                "chain_score": 0.5123,
                "total_metric_improvement": 0.12,
                "final_confidence": 0.74,
                "chain_task_ids": ["task_100", "task_101"],
                "task_kinds": ["mutation_variance_test", "law_validation"],
            }
        ]
    }
    rows = build_memory_rows_from_top_chains(payload)
    assert len(rows) == 1
    row = rows[0]
    assert row["memory_id"] == "chain::task_100::law_fixture_001"
    assert row["memory_type"] == "top_chain"
    assert row["root_task_id"] == "task_100"
    assert row["law_id"] == "law_fixture_001"
    assert row["final_law_id"] == "law_fixture_001"
    assert row["kinds_text"] == "mutation_variance_test|law_validation"
    assert row["phases_text"] == "exploration|validation"
    assert "improvement=0.120000" in row["summary_text"]
    assert row["phase"] == "exploration|validation"
    assert abs(float(row["chain_score"]) - 0.5123) < 1e-9
    assert "payload_json" in row
