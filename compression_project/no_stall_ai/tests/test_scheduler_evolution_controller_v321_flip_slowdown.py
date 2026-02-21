from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def _base_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": [], "sensor_stability": {"latest": 0.88, "avg_7d": 0.86}})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})
    return health, feedback, weights, out


def test_v321_flip_negative_forces_slowdown_and_caps_rate(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history_flip_neg.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)

    rows = []
    for i in range(1, 12):
        rows.append(
            {
                "date": f"2026-02-{i:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.10 + (i * 0.03),
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "evolution_rule_update_rate": 0.45 + (i * 0.03),
                "evolution_causal_score_latest": 0.95 - (i * 0.06),
                "evolution_causal_delta_rate": 0.01 + (i * 0.004),
                "evolution_reasoning_stability_latest": 0.90 - (i * 0.04),
                "evolution_causal_confidence": 0.90,
                "evolution_causal_evolution_bias": 0.20,  # previous sign=positive for flip detection
                "evolution_causal_speed_factor": 0.95,
                "evolution_causal_vector": {
                    "score_stability": 0.12,
                    "delta_drift": -0.05,
                    "stability_rate": 0.08,
                },
            }
        )
    _write_jsonl(history, rows)

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert str(d["signals"]["causal_bias_flip"]) == "positive_to_negative"
    assert "causal_bias_flip_negative" in d["risk_flags"]
    assert str(d["mode"]) == "slowdown"
    assert str(d["reason"]) == "causal_bias_flip_negative"
    assert bool(d["signals"]["causal_flip_slowdown_applied"]) is True
    assert float(d["targets"]["rule_update_rate"]) <= 0.5


def test_v321_flip_positive_does_not_apply_forced_slowdown(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history_flip_pos.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)

    rows = []
    for i in range(1, 12):
        rows.append(
            {
                "date": f"2026-02-{i:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": max(0.01, 0.30 - (i * 0.02)),
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "evolution_rule_update_rate": 0.50 + (i * 0.02),
                "evolution_causal_score_latest": 0.10 + (i * 0.03),
                "evolution_causal_delta_rate": 0.004 + (i * 0.001),
                "evolution_reasoning_stability_latest": 0.45 + (i * 0.04),
                "evolution_causal_confidence": 0.90,
                "evolution_causal_evolution_bias": -0.20,  # previous sign=negative for flip-positive
                "evolution_causal_speed_factor": 1.02,
                "evolution_causal_vector": {
                    "score_stability": -0.12,
                    "delta_drift": 0.05,
                    "stability_rate": -0.08,
                },
            }
        )
    _write_jsonl(history, rows)

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert str(d["signals"]["causal_bias_flip"]) in ("negative_to_positive", "none")
    assert "causal_bias_flip_negative" not in d["risk_flags"]
    assert bool(d["signals"]["causal_flip_slowdown_applied"]) is False

