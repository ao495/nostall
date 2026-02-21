from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_v20_evolution_boost_when_stable_streak(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    rows = []
    for i in range(7):
        rows.append(
            {
                "date": f"2026-02-1{i}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.08,
                "decision_trace_weight_delta": {"drift_variance": 0.001, "match_rate": -0.001},
            }
        )
    _write_jsonl(history, rows)
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": []})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    assert d["mode"] == "boost"
    assert d["targets"]["beta"] > 0.05
    assert 0.2 <= float(d["targets"]["rule_update_rate"]) <= 1.0
    assert float(d["targets"]["rule_update_rate"]) < 1.0


def test_v20_evolution_slowdown_on_warning_or_drift_guard(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    _write_jsonl(
        history,
        [
            {"date": "2026-02-18", "mini_feedback_applied": True, "mini_health_class": "yellow", "decision_trace_drift_sensor": 0.24},
            {"date": "2026-02-19", "mini_feedback_applied": False, "mini_health_class": "yellow", "decision_trace_drift_sensor": 0.26},
        ],
    )
    _write_json(health, {"ok": True, "warnings": ["w1", "w2"], "errors": []})
    _write_json(feedback, {"guard_reasons": ["drift_guard"]})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    assert d["mode"] == "slowdown"
    assert d["targets"]["beta"] == 0.0
    assert 0.2 <= float(d["targets"]["rule_update_rate"]) <= 0.5


def test_v20_evolution_freeze_on_errors(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    _write_jsonl(history, [{"date": "2026-02-19", "mini_feedback_applied": False, "mini_health_class": "red"}])
    _write_json(health, {"ok": False, "warnings": [], "errors": ["parse_error"]})
    _write_json(feedback, {"guard_reasons": []})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    assert d["mode"] == "freeze"
    assert d["freeze"] is True
    assert d["targets"]["beta"] == 0.0
    assert abs(float(d["targets"]["rule_update_rate"]) - 0.0) < 1e-9


def test_v20_evolution_defrost_from_freeze(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    prev = tmp_path / "prev_decision.json"
    out = tmp_path / "evolution_control_decision.json"

    _write_jsonl(
        history,
        [
            {"date": "2026-02-18", "mini_feedback_applied": True, "mini_health_class": "green", "decision_trace_drift_sensor": 0.16},
            {"date": "2026-02-19", "mini_feedback_applied": True, "mini_health_class": "green", "decision_trace_drift_sensor": 0.14},
        ],
    )
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": []})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})
    _write_json(prev, {"mode": "freeze"})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=prev,
        output_json=out,
    )
    assert d["mode"] == "normal"
    assert d["reason"] == "defrost"


def test_v20_evolution_respects_config_override(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    cfg = tmp_path / "evolution_config.json"
    out = tmp_path / "evolution_control_decision.json"
    profile_dir = tmp_path / "profiles_empty"
    profile_dir.mkdir(parents=True, exist_ok=True)

    _write_jsonl(
        history,
        [
            {
                "date": "2026-02-19",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.10,
                "decision_trace_weight_delta": {"drift_variance": 0.001},
            }
        ],
    )
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": []})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})
    _write_json(
        cfg,
        {
            "boost_conditions": {
                "feedback_applied_streak_min": 1,
                "health_green_streak_min": 1,
                "drift_7d_lt": 0.2,
                "weight_delta_std_7d_lt": 0.05,
            },
            "targets": {"boost": {"beta": 0.07, "alpha_step_up": 0.004}},
        },
    )

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        config_json=cfg,
        profile="balanced",
        profile_dir=profile_dir,
        output_json=out,
    )
    assert d["mode"] == "boost"
    assert abs(float(d["targets"]["beta"]) - 0.07) < 1e-9
