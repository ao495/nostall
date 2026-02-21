from __future__ import annotations

import json
import sys
from pathlib import Path

from no_stall_ai.no_stall.dashboard import build_step_learning_dashboard


def test_step_learning_dashboard_builds_with_data_and_empty(tmp_path: Path, monkeypatch) -> None:
    logs = tmp_path / "parallel_logs"
    logs.mkdir(parents=True)
    (logs / "step_logic_metrics_20260214.jsonl").write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "node": "n1",
                        "mini_id": "m1",
                        "strategy_mode": "research_opt",
                        "success": True,
                        "output_schema_ok": True,
                        "safe_fallback_used": False,
                        "failure_type": "none",
                        "timestamp": "2026-02-14T10:00:00+00:00",
                        "metrics": {"sigma_after": 0.9},
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "node": "n1",
                        "mini_id": "m1",
                        "strategy_mode": "research_opt",
                        "success": False,
                        "output_schema_ok": False,
                        "safe_fallback_used": True,
                        "failure_type": "constraint_violation",
                        "timestamp": "2026-02-14T11:00:00+00:00",
                        "metrics": {"sigma_after": 0.6},
                    },
                    ensure_ascii=False,
                ),
            ]
        ),
        encoding="utf-8",
    )

    out_html = tmp_path / "step_learning_dashboard.html"
    out_json = tmp_path / "step_learning_dashboard.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_step_learning_dashboard.py",
            "--log-root",
            str(logs),
            "--out-html",
            str(out_html),
            "--out-json",
            str(out_json),
        ],
    )
    build_step_learning_dashboard.main()
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert payload["record_count"] == 2
    assert "trends" in payload["panels"]
    assert "node_failure" in payload["panels"]
    assert "mini_success" in payload["panels"]
    assert "correlations" in payload["panels"]

    # empty generation should still succeed
    out_html2 = tmp_path / "empty.html"
    out_json2 = tmp_path / "empty.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "build_step_learning_dashboard.py",
            "--log-root",
            str(tmp_path / "missing_logs"),
            "--out-html",
            str(out_html2),
            "--out-json",
            str(out_json2),
        ],
    )
    build_step_learning_dashboard.main()
    payload2 = json.loads(out_json2.read_text(encoding="utf-8"))
    assert payload2["record_count"] == 0

