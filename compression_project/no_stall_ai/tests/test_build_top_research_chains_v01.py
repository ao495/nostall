from __future__ import annotations

import json
from pathlib import Path

from no_stall.research.build_top_research_chains_v01 import build_top_research_chains_v01


def test_build_top_research_chains_from_map(tmp_path):
    map_path = tmp_path / "research_map.jsonl"
    out_json = tmp_path / "top_research_chains_v01.json"
    out_md = tmp_path / "top_research_chains_v01.md"

    rows = [
        {
            "timestamp": "2026-03-12T10:00:00+00:00",
            "node_type": "task_created",
            "type": "task_created",
            "task_id": "task_001",
            "kind": "mutation_variance_test",
            "research_phase": "exploration",
            "parent_task_id": None,
        },
        {
            "timestamp": "2026-03-12T10:01:00+00:00",
            "node_type": "task_created",
            "type": "task_created",
            "task_id": "task_002",
            "kind": "diversity_expansion",
            "research_phase": "exploration",
            "parent_task_id": "task_001",
        },
        {
            "timestamp": "2026-03-12T10:02:00+00:00",
            "node_type": "law_candidate",
            "type": "law_candidate",
            "task_id": "task_002",
            "derived_from": "task_002",
            "law_id": "law_001",
            "metric": "score",
            "improvement": 0.14,
            "confidence": 0.71,
        },
        {
            "timestamp": "2026-03-12T10:03:00+00:00",
            "node_type": "task_created",
            "type": "task_created",
            "task_id": "task_003",
            "kind": "law_validation",
            "research_phase": "validation",
            "parent_task_id": None,
        },
        {
            "timestamp": "2026-03-12T10:04:00+00:00",
            "node_type": "law_candidate",
            "type": "law_candidate",
            "task_id": "task_003",
            "derived_from": "task_003",
            "law_id": "law_002",
            "metric": "score",
            "improvement": 0.05,
            "confidence": 0.9,
        },
    ]
    map_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")

    payload = build_top_research_chains_v01(map_jsonl=map_path, out_json=out_json, out_md=out_md, top_n=5)
    assert payload["version"] == "top_research_chains_v01"
    assert payload["chain_count"] == 2
    assert len(payload["chains"]) == 2

    first = payload["chains"][0]
    assert first["root_task_id"] == "task_001"
    assert first["chain_task_ids"] == ["task_001", "task_002"]
    assert first["law_id"] == "law_001"

    assert out_json.exists()
    assert out_md.exists()
    md = out_md.read_text(encoding="utf-8")
    assert "Top Research Chains v01" in md
    assert "task_001 -> task_002 -> law_001" in md
