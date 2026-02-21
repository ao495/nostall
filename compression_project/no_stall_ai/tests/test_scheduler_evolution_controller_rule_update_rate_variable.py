from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_rule_update_rate_variable_low_stability(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    _write_jsonl(
        history,
        [
            {
                "date": "2026-02-18",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.4,
            },
            {
                "date": "2026-02-19",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.4,
            },
        ],
    )
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(
        feedback,
        {
            "guard_reasons": [],
            "sensor_stability": {
                "latest": 0.2,
                "avg_7d": 0.2,
            },
        },
    )
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    rate = float(d["targets"]["rule_update_rate"])
    assert d["mode"] == "slowdown"
    assert 0.2 <= rate <= 0.4
    assert "variable_control" in str(d["signals"]["rule_update_rate_reason"])
    assert isinstance(d["signals"]["rule_update_rate_factors"], dict)


def test_rule_update_rate_external_spike_penalty(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback_no_spike = tmp_path / "mini_feedback_report_no_spike.json"
    feedback_spike = tmp_path / "mini_feedback_report_spike.json"
    weights = tmp_path / "scheduler_weights.json"
    out_a = tmp_path / "evolution_control_decision_no_spike.json"
    out_b = tmp_path / "evolution_control_decision_spike.json"

    _write_jsonl(
        history,
        [
            {
                "date": "2026-02-18",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.2,
                "mini_feedback_law_template_external_ratio": 0.2,
            },
            {
                "date": "2026-02-19",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.2,
                "mini_feedback_law_template_external_ratio": 0.2,
            },
        ],
    )
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(
        feedback_no_spike,
        {
            "guard_reasons": [],
            "sensor_stability": {"latest": 0.8, "avg_7d": 0.8},
            "law_template_source_summary": {"latest_source": "internal", "external_ratio": 0.2},
        },
    )
    _write_json(
        feedback_spike,
        {
            "guard_reasons": [],
            "sensor_stability": {"latest": 0.8, "avg_7d": 0.8},
            "law_template_source_summary": {"latest_source": "external", "external_ratio": 0.6},
        },
    )
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d_no_spike = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback_no_spike,
        weights_state_json=weights,
        prev_decision_json=out_a,
        output_json=out_a,
    )
    d_spike = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback_spike,
        weights_state_json=weights,
        prev_decision_json=out_b,
        output_json=out_b,
    )

    r_no = float(d_no_spike["targets"]["rule_update_rate"])
    r_sp = float(d_spike["targets"]["rule_update_rate"])
    assert r_sp < r_no
    assert r_no > 0.0
    assert ((r_no - r_sp) / r_no) >= 0.1
