from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.research import build_civilization_dashboard as builder


def test_build_civilization_dashboard_payload_and_outputs(tmp_path: Path, monkeypatch) -> None:
    map_data = {
        "nodes": [
            {"id": "a", "pass_count": 3, "node_importance_final": 0.8},
            {"id": "b", "pass_count": 0, "node_importance_final": 0.2},
        ],
        "edges": [{"from": "a", "to": "b", "success_rate": 0.7}],
        "weights_history": [
            {
                "importance": 1.0,
                "goal": 0.5,
                "danger": 0.8,
                "reward": 0.2,
                "reward_detail": {
                    "success": 0.25,
                    "goal_progress": 0.10,
                    "goal_reached": 0.06,
                    "runtime_eff": 0.03,
                    "drift_penalty": -0.05,
                    "failure_penalty": -0.02,
                },
            }
        ],
    }
    reasoner_data = {"report": {"average_core_score_after": 0.72}}

    map_path = tmp_path / "map_viewer_data.json"
    reasoner_path = tmp_path / "reasoner_daily_report_data.json"
    out_json = tmp_path / "civilization_dashboard_data.json"
    out_html = tmp_path / "civilization_dashboard.html"
    history_jsonl = tmp_path / "civilization_dashboard_timeseries.jsonl"
    map_path.write_text(json.dumps(map_data, ensure_ascii=False), encoding="utf-8")
    reasoner_path.write_text(json.dumps(reasoner_data, ensure_ascii=False), encoding="utf-8")

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_civilization_dashboard.py",
            "--map-viewer-data",
            str(map_path),
            "--reasoner-data",
            str(reasoner_path),
            "--output-json",
            str(out_json),
            "--output-html",
            str(out_html),
            "--history-jsonl",
            str(history_jsonl),
        ],
    )
    builder.main()

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert "civilization_overview" in payload
    assert "structure_dynamics" in payload
    assert "policy_dynamics" in payload
    assert "evolution_signals" in payload
    assert "tomorrow_forecast" in payload
    assert "weekly_forecast" in payload
    assert "stability_risk_index" in payload
    assert "value" in payload["stability_risk_index"]
    assert "phase_label" in payload["evolution_signals"]
    assert out_html.exists()
    assert history_jsonl.exists()
