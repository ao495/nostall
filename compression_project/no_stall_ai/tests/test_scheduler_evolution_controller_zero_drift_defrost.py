from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_zero_drift_defrost_trigger_by_count_and_stability(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    rows = []
    for i in range(10):
        rows.append(
            {
                "date": f"2026-02-{10+i:02d}",
                "reasoning_mode": "safe",
                "zero_drift_auto": i < 6,
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.15,
                "mini_feedback_law_template_external_ratio": 0.2,
            }
        )
    _write_jsonl(history, rows)
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"sensor_stability": {"latest": 0.70, "avg_7d": 0.70}, "guard_reasons": []})
    _write_json(weights, {"alpha": 0.05, "weights": {}})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    assert d["mode"] == "slowdown"
    assert d["evolution_speed"] == "slowdown"
    assert "zero_drift_degraded" in str(d["evolution_speed_reason"])
    assert "flip_freq_lv0" in str(d["evolution_speed_reason"])
    assert d["trend"]["zero_drift_state"] == "defrost"
    assert d["signals"]["zero_drift_defrost"] is True
    assert d["signals"]["zero_drift_defrost_mode"] == "stable"
    assert "zero_drift_degraded" in d["risk_flags"]
