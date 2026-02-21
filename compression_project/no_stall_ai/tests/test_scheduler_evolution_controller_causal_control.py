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
    _write_json(feedback, {"guard_reasons": [], "sensor_stability": {"latest": 0.85, "avg_7d": 0.85}})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})
    return health, feedback, weights, out


def test_causal_control_positive_increases_rate(tmp_path: Path) -> None:
    history_pos = tmp_path / "scheduler_history_pos.jsonl"
    history_base = tmp_path / "scheduler_history_base.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)

    rows_pos = []
    rows_base = []
    for i in range(1, 10):
        rows_pos.append(
            {
                "date": f"2026-02-{i:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": max(0.01, 0.35 - (i * 0.03)),
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "evolution_rule_update_rate": 0.45 + (i * 0.03),
                "evolution_causal_score_latest": 0.05 + (i * 0.03),
                "evolution_causal_delta_rate": 0.005 + (i * 0.002),
                "evolution_reasoning_stability_latest": 0.40 + (i * 0.05),
                "evolution_causal_confidence": 0.90,
            }
        )
        rows_base.append(
            {
                "date": f"2026-02-{i:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": max(0.01, 0.35 - (i * 0.03)),
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "evolution_rule_update_rate": 0.45 + (i * 0.03),
                "evolution_causal_score_latest": 0.0,
                "evolution_causal_delta_rate": 0.0,
                "evolution_reasoning_stability_latest": 0.0,
                "evolution_causal_confidence": 0.0,
            }
        )
    _write_jsonl(history_pos, rows_pos)
    _write_jsonl(history_base, rows_base)

    d_pos = evaluate_evolution_control(
        history_jsonl=history_pos,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    d_base = evaluate_evolution_control(
        history_jsonl=history_base,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert float(d_pos["signals"]["causal_rate_factor"]) > 1.0
    assert float(d_pos["targets"]["rule_update_rate"]) > float(d_base["targets"]["rule_update_rate"])


def test_causal_control_negative_decreases_rate(tmp_path: Path) -> None:
    history_neg = tmp_path / "scheduler_history_neg.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)

    rows_neg = []
    for i in range(1, 10):
        rows_neg.append(
            {
                "date": f"2026-02-{i:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.08 + (i * 0.03),
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "evolution_rule_update_rate": 0.85 - (i * 0.02),
                "evolution_causal_score_latest": 0.95 - (i * 0.05),
                "evolution_causal_delta_rate": 0.01 + (i * 0.003),
                "evolution_reasoning_stability_latest": 0.20 + (i * 0.02),
                "evolution_causal_confidence": 0.90,
            }
        )
    _write_jsonl(history_neg, rows_neg)

    d_neg = evaluate_evolution_control(
        history_jsonl=history_neg,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert float(d_neg["signals"]["causal_rate_factor"]) < 1.0
    assert str(d_neg["signals"]["causal_rate_reason"]) in ("causal_negative", "causal_within_epsilon")


def test_causal_control_low_confidence_gate_neutral(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history_low_conf.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)

    rows = []
    for i in range(1, 10):
        rows.append(
            {
                "date": f"2026-02-{i:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.10,
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "evolution_rule_update_rate": 0.70,
                "evolution_causal_score_latest": 0.80,
                "evolution_causal_delta_rate": 0.05,
                "evolution_reasoning_stability_latest": 0.85,
                "evolution_causal_confidence": 0.10,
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

    assert abs(float(d["signals"]["causal_rate_factor"]) - 1.0) < 1e-9
    assert str(d["signals"]["causal_rate_reason"]) == "causal_low_confidence_gate"
