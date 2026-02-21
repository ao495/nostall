from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_apply_mini_feedback import apply_mini_feedback


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_v19_feedback_applies_when_green_and_stable(tmp_path: Path) -> None:
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    status = tmp_path / "scheduler_status.json"
    history = tmp_path / "scheduler_history.jsonl"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "mini_feedback_report.json"

    rows = []
    for i in range(8):
        rows.append(
            json.dumps(
                {
                    "timestamp": f"2026-02-1{i}T00:00:00+00:00",
                    "date": f"2026-02-1{i}",
                    "mini_id": f"m{i}",
                    "scheduler_policy_score": 0.70,
                    "scheduler_policy_bonus": 0.02,
                    "selector_score": 0.75,
                    "retire": False,
                    "scheduler_policy_trace": {
                        "features": {
                            "drift_rate": 0.08,
                            "match_rate": 0.82,
                            "role_ratio_diff": 0.10,
                            "revision_recent": 0.10,
                            "failure_recent": 0.0,
                        },
                        "sensor_stability_score": 0.84,
                        "recovery_trace": {
                            "law_correction": {
                                "law_template_source": "external" if i % 2 == 0 else "internal"
                            }
                        },
                    },
                },
                ensure_ascii=False,
            )
        )
    mini_trace.write_text("\n".join(rows) + "\n", encoding="utf-8")

    _write_json(mini_health, {"ok": True, "errors": [], "warnings": []})
    _write_json(status, {"summary": {"failed": 0}})
    history.write_text(
        "\n".join(
            [
                json.dumps({"decision_trace_drift_sensor": 0.10}, ensure_ascii=False),
                json.dumps({"decision_trace_drift_sensor": 0.12}, ensure_ascii=False),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    _write_json(
        weights,
        {
            "weights": {
                "drift_variance": 0.42,
                "match_rate": 0.18,
                "role_ratio_diff": 0.12,
                "revision_recent": 0.16,
                "failure_count_recent": 0.12,
            },
            "alpha": 0.05,
        },
    )

    payload = apply_mini_feedback(
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=mini_health,
        status_json=status,
        history_jsonl=history,
        weights_state_json=weights,
        output_json=out,
        beta=0.03,
    )
    assert payload["applied"] is True
    assert payload["beta"] > 0.0
    assert any(abs(float(v)) > 0.0 for v in payload["weight_update"]["delta"].values())
    src = payload.get("law_template_source_summary", {})
    assert src.get("total_observed", 0) > 0
    assert "external" in (src.get("counts", {}) or {})
    ss = payload.get("sensor_stability", {})
    assert abs(float(ss.get("latest", 0.0)) - 0.84) < 1e-9
    assert float(ss.get("avg_7d", 0.0)) > 0.0


def test_v19_feedback_blocked_when_health_not_green(tmp_path: Path) -> None:
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    status = tmp_path / "scheduler_status.json"
    history = tmp_path / "scheduler_history.jsonl"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "mini_feedback_report.json"

    mini_trace.write_text("", encoding="utf-8")
    _write_json(mini_health, {"ok": False, "errors": ["x"], "warnings": []})
    _write_json(status, {"summary": {"failed": 0}})
    history.write_text(json.dumps({"decision_trace_drift_sensor": 0.1}) + "\n", encoding="utf-8")
    _write_json(weights, {"weights": {"drift_variance": 0.42, "match_rate": 0.18, "role_ratio_diff": 0.12, "revision_recent": 0.16, "failure_count_recent": 0.12}, "alpha": 0.05})

    payload = apply_mini_feedback(
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=mini_health,
        status_json=status,
        history_jsonl=history,
        weights_state_json=weights,
        output_json=out,
        beta=0.03,
    )
    assert payload["applied"] is False
    assert "health_not_green" in payload["guard_reasons"]
    assert payload["beta"] == 0.0


def test_v19_feedback_blocked_when_scheduler_drift_high(tmp_path: Path) -> None:
    mini_trace = tmp_path / "mini_decision_trace.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    status = tmp_path / "scheduler_status.json"
    history = tmp_path / "scheduler_history.jsonl"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "mini_feedback_report.json"

    mini_trace.write_text(
        json.dumps(
            {
                "timestamp": "2026-02-19T00:00:00+00:00",
                "date": "2026-02-19",
                "mini_id": "m1",
                "scheduler_policy_score": 0.7,
                "scheduler_policy_bonus": 0.02,
                "selector_score": 0.7,
                "retire": False,
                "scheduler_policy_trace": {"features": {"drift_rate": 0.1, "match_rate": 0.8, "role_ratio_diff": 0.1, "revision_recent": 0.1, "failure_recent": 0.0}},
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    _write_json(mini_health, {"ok": True, "errors": [], "warnings": []})
    _write_json(status, {"summary": {"failed": 0}})
    history.write_text(
        "\n".join([json.dumps({"decision_trace_drift_sensor": 0.20}), json.dumps({"decision_trace_drift_sensor": 0.18})]) + "\n",
        encoding="utf-8",
    )
    _write_json(weights, {"weights": {"drift_variance": 0.42, "match_rate": 0.18, "role_ratio_diff": 0.12, "revision_recent": 0.16, "failure_count_recent": 0.12}, "alpha": 0.05})

    payload = apply_mini_feedback(
        mini_trace_jsonl=mini_trace,
        mini_trace_health_json=mini_health,
        status_json=status,
        history_jsonl=history,
        weights_state_json=weights,
        output_json=out,
        beta=0.03,
    )
    assert payload["applied"] is False
    assert "drift_guard" in payload["guard_reasons"]

