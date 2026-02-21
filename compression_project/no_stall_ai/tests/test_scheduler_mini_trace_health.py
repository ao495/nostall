from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.check_mini_trace_health import check_mini_trace_health


def test_mini_trace_health_ok(tmp_path: Path) -> None:
    trace = tmp_path / "mini_decision_trace.jsonl"
    out = tmp_path / "mini_trace_health.json"
    trace.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "timestamp": "2026-02-19T00:00:01+00:00",
                        "date": "2026-02-19",
                        "mini_id": "m1",
                        "scheduler_policy_score": 0.62,
                        "scheduler_policy_bonus": 0.012,
                        "selector_score": 0.71,
                    },
                    ensure_ascii=False,
                ),
                json.dumps(
                    {
                        "timestamp": "2026-02-19T00:00:02+00:00",
                        "date": "2026-02-19",
                        "mini_id": "m2",
                        "scheduler_policy_score": 0.66,
                        "scheduler_policy_bonus": 0.018,
                        "selector_score": 0.75,
                    },
                    ensure_ascii=False,
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    payload = check_mini_trace_health(mini_trace_jsonl=trace, output_json=out, min_recent_rows=1, recent_window=20)
    assert payload["ok"] is True
    assert out.exists()
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["ok"] is True
    assert saved["stats"]["recent_rows"] == 2


def test_mini_trace_health_detects_invalid_row(tmp_path: Path) -> None:
    trace = tmp_path / "mini_decision_trace.jsonl"
    out = tmp_path / "mini_trace_health.json"
    trace.write_text(
        json.dumps(
            {
                "timestamp": "2026-02-19T00:00:01+00:00",
                "date": "2026-02-19",
                "mini_id": "",
                "scheduler_policy_score": "bad",
                "scheduler_policy_bonus": 0.01,
                "selector_score": 0.5,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    payload = check_mini_trace_health(mini_trace_jsonl=trace, output_json=out, min_recent_rows=1, recent_window=20)
    assert payload["ok"] is False
    assert any("missing_mini_id" in e for e in payload["errors"])
    assert any("non_numeric_policy_score" in e for e in payload["errors"])

