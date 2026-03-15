from __future__ import annotations

import json
from pathlib import Path

from no_stall.research import build_top_research_chains_dashboard_v01 as dash_mod
from no_stall.research.build_top_research_chains_dashboard_v01 import (
    build_top_research_chains_dashboard_v01,
)


def test_build_top_research_chains_dashboard_html(tmp_path):
    chains_json = tmp_path / "top_research_chains_v01.json"
    output_html = tmp_path / "top_research_chains_v01.html"
    payload = {
        "version": "top_research_chains_v01",
        "source_map_jsonl": "no_stall/research/queue/research_map.jsonl",
        "chain_count": 1,
        "top_n": 10,
        "chains": [
            {
                "root_task_id": "task_001",
                "chain_task_ids": ["task_001", "task_002"],
                "chain_length": 2,
                "task_kinds": ["mutation_variance_test", "law_validation"],
                "research_phases": ["exploration", "validation"],
                "law_id": "law_001",
                "total_metric_improvement": 0.14,
                "final_confidence": 0.71,
                "chain_score": 0.42,
            }
        ],
    }
    chains_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    result = build_top_research_chains_dashboard_v01(
        chains_json=str(chains_json),
        output_html=str(output_html),
    )
    assert result["ok"] is True
    assert output_html.exists()
    html = output_html.read_text(encoding="utf-8")
    assert "Top Research Chains" in html
    assert 'id="topNFilter"' in html
    assert 'id="phaseFilter"' in html
    assert 'id="lawOnlyFilter"' in html
    assert "task_001" in html
    assert "law_001" in html
    assert "Similar chain candidates" in html
    assert "validate_action" in html
    assert "deepen_action" in html
    assert "rerun_action" in html


def test_dashboard_embeds_structural_similar_candidates(tmp_path, monkeypatch):
    chains_json = tmp_path / "top_research_chains_v01.json"
    output_html = tmp_path / "top_research_chains_v01.html"
    payload = {
        "chains": [
            {
                "root_task_id": "task_base",
                "chain_task_ids": ["task_base"],
                "chain_length": 1,
                "task_kinds": ["law_validation"],
                "research_phases": ["validation"],
                "law_id": "law_base",
                "total_metric_improvement": 0.12,
                "final_confidence": 0.74,
                "chain_score": 0.4,
            }
        ]
    }
    chains_json.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(
        dash_mod,
        "_load_memory_rows_from_duckdb",
        lambda _: [
            {
                "root_task_id": "task_hist",
                "law_id": "law_hist",
                "task_kinds": ["law_validation"],
                "research_phases": ["validation"],
                "total_metric_improvement": 0.11,
                "final_confidence": 0.72,
                "chain_score": 0.39,
            }
        ],
    )
    result = build_top_research_chains_dashboard_v01(
        chains_json=str(chains_json),
        output_html=str(output_html),
    )
    assert result["ok"] is True
    assert result["memory_row_count"] == 1
    html = output_html.read_text(encoding="utf-8")
    assert "task_hist" in html
    assert "law_hist" in html
    assert "reason-badge" in html
    assert "validate_action" in html
    assert "deepen_action" in html
    assert "rerun_action" in html
