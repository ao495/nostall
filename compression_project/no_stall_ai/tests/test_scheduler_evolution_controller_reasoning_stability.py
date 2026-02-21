from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_reasoning_stability_classification_low_mid_high(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    mini_health = tmp_path / "mini_trace_health.json"
    mini_feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    prev = tmp_path / "evolution_control_decision.json"
    out = tmp_path / "out.json"

    history.write_text("", encoding="utf-8")
    _write_json(mini_health, {"ok": True, "warnings": [], "errors": []})
    _write_json(weights, {"alpha": 0.05, "weights": {}})
    _write_json(prev, {"mode": "normal"})

    _write_json(mini_feedback, {"sensor_stability": {"latest": 0.52, "avg_7d": 0.50}})
    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        weights_state_json=weights,
        prev_decision_json=prev,
        output_json=out,
    )
    assert d["trend"]["reasoning_stability"] == "low"

    _write_json(mini_feedback, {"sensor_stability": {"latest": 0.70, "avg_7d": 0.70}})
    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        weights_state_json=weights,
        prev_decision_json=prev,
        output_json=out,
    )
    assert d["trend"]["reasoning_stability"] == "mid"

    _write_json(mini_feedback, {"sensor_stability": {"latest": 0.90, "avg_7d": 0.90}})
    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=mini_health,
        mini_feedback_json=mini_feedback,
        weights_state_json=weights,
        prev_decision_json=prev,
        output_json=out,
    )
    assert d["trend"]["reasoning_stability"] == "high"

