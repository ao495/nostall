from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def _base_row(date: str, flip: str) -> dict:
    return {
        "date": date,
        "mini_feedback_applied": True,
        "mini_health_class": "green",
        "decision_trace_drift_sensor": 0.08,
        "decision_trace_weight_delta": {"drift_variance": 0.001},
        "evolution_rule_update_rate": 0.8,
        "evolution_causal_score_latest": 0.2,
        "evolution_causal_delta_rate": 0.01,
        "evolution_reasoning_stability_latest": 0.82,
        "evolution_causal_confidence": 0.9,
        "evolution_causal_evolution_bias": 0.05,
        "evolution_causal_speed_factor": 1.0,
        "evolution_causal_vector": {
            "score_stability": 0.04,
            "delta_drift": -0.02,
            "stability_rate": 0.03,
        },
        "evolution_causal_bias_flip": flip,
    }


def _run(tmp_path: Path, rows: list[dict]) -> dict:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"
    _write_jsonl(history, rows)
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": [], "sensor_stability": {"latest": 0.88, "avg_7d": 0.86}})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})
    return evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )


def test_reason_merge_includes_flip_freq_lv0(tmp_path: Path) -> None:
    rows = [_base_row("2026-02-14", "none"), _base_row("2026-02-15", "none")]
    d = _run(tmp_path, rows)
    assert "flip_freq_lv0" in str(d.get("evolution_speed_reason", ""))


def test_reason_merge_includes_flip_freq_lv1(tmp_path: Path) -> None:
    rows = [
        _base_row("2026-02-14", "positive_to_negative"),
        _base_row("2026-02-15", "none"),
        _base_row("2026-02-16", "positive_to_negative"),
        _base_row("2026-02-17", "none"),
        _base_row("2026-02-18", "positive_to_negative"),
        _base_row("2026-02-19", "none"),
    ]
    d = _run(tmp_path, rows)
    r = str(d.get("evolution_speed_reason", ""))
    assert "flip_freq_lv1" in r
    assert r.count("flip_freq_lv1") == 1


def test_reason_merge_includes_flip_freq_lv2(tmp_path: Path) -> None:
    rows = [
        _base_row("2026-02-14", "positive_to_negative"),
        _base_row("2026-02-15", "positive_to_negative"),
        _base_row("2026-02-16", "positive_to_negative"),
        _base_row("2026-02-17", "none"),
        _base_row("2026-02-18", "positive_to_negative"),
        _base_row("2026-02-19", "positive_to_negative"),
    ]
    d = _run(tmp_path, rows)
    r = str(d.get("evolution_speed_reason", ""))
    assert "flip_freq_lv2" in r
    assert r.count("flip_freq_lv2") == 1

