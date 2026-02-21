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


def _mk_row(date: str, flip: str) -> dict:
    return {
        "date": date,
        "mini_feedback_applied": True,
        "mini_health_class": "green",
        "decision_trace_drift_sensor": 0.08,
        "decision_trace_weight_delta": {"drift_variance": 0.001},
        "evolution_rule_update_rate": 0.80,
        "evolution_causal_score_latest": 0.20,
        "evolution_causal_delta_rate": 0.01,
        "evolution_reasoning_stability_latest": 0.82,
        "evolution_causal_confidence": 0.90,
        "evolution_causal_evolution_bias": 0.05,
        "evolution_causal_speed_factor": 1.00,
        "evolution_causal_vector": {
            "score_stability": 0.04,
            "delta_drift": -0.02,
            "stability_rate": 0.03,
        },
        "evolution_causal_bias_flip": flip,
    }


def test_v33_flip_threshold_level1_caps_rate_035(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)
    rows = [
        _mk_row("2026-02-14", "positive_to_negative"),
        _mk_row("2026-02-15", "none"),
        _mk_row("2026-02-16", "positive_to_negative"),
        _mk_row("2026-02-17", "none"),
        _mk_row("2026-02-18", "positive_to_negative"),
        _mk_row("2026-02-19", "none"),
    ]
    _write_jsonl(history, rows)

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert int(d["signals"]["flip_negative_count_7d"]) == 3
    assert int(d["signals"]["causal_flip_slowdown_level"]) == 1
    assert str(d["signals"]["evolution_speed_reason_flip_level"]) == "flip_freq_lv1"
    assert "flip_freq_lv1" in str(d["evolution_speed_reason"])
    assert str(d["mode"]) == "slowdown"
    assert float(d["targets"]["rule_update_rate"]) <= 0.35


def test_v33_flip_threshold_level2_caps_rate_020_and_high_freq_flag(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)
    rows = [
        _mk_row("2026-02-14", "positive_to_negative"),
        _mk_row("2026-02-15", "positive_to_negative"),
        _mk_row("2026-02-16", "positive_to_negative"),
        _mk_row("2026-02-17", "none"),
        _mk_row("2026-02-18", "positive_to_negative"),
        _mk_row("2026-02-19", "positive_to_negative"),
    ]
    _write_jsonl(history, rows)

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert int(d["signals"]["flip_negative_count_7d"]) == 5
    assert int(d["signals"]["causal_flip_slowdown_level"]) == 2
    assert str(d["signals"]["evolution_speed_reason_flip_level"]) == "flip_freq_lv2"
    assert "flip_freq_lv2" in str(d["evolution_speed_reason"])
    assert str(d["mode"]) == "slowdown"
    assert float(d["targets"]["rule_update_rate"]) <= 0.2
    assert "causal_flip_negative_high_frequency" in d["risk_flags"]


def test_v33_flip_threshold_level0_keeps_default_behavior(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health, feedback, weights, out = _base_inputs(tmp_path)
    rows = [
        _mk_row("2026-02-14", "none"),
        _mk_row("2026-02-15", "none"),
        _mk_row("2026-02-16", "none"),
        _mk_row("2026-02-17", "none"),
        _mk_row("2026-02-18", "none"),
        _mk_row("2026-02-19", "none"),
    ]
    _write_jsonl(history, rows)

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )

    assert int(d["signals"]["flip_negative_count_7d"]) == 0
    assert int(d["signals"]["causal_flip_slowdown_level"]) == 0
    assert str(d["signals"]["evolution_speed_reason_flip_level"]) == "flip_freq_lv0"
    assert "flip_freq_lv0" in str(d["evolution_speed_reason"])
    assert "causal_flip_negative_high_frequency" not in d["risk_flags"]
