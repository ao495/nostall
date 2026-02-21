from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_profile_safe_prefers_slowdown_when_warning_exists(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"
    profile_dir = tmp_path / "profiles"
    profile_dir.mkdir(parents=True, exist_ok=True)
    _write_json(profile_dir / "safe.json", {"slowdown_conditions": {"warnings_gt": 0}})

    _write_jsonl(
        history,
        [{"date": "2026-02-19", "mini_feedback_applied": True, "mini_health_class": "green", "decision_trace_drift_sensor": 0.1}],
    )
    _write_json(health, {"ok": True, "warnings": ["w"], "errors": []})
    _write_json(feedback, {"guard_reasons": []})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        profile="safe",
        profile_dir=profile_dir,
        output_json=out,
    )
    assert d["profile"] == "safe"
    assert d["mode"] == "slowdown"


def test_profile_aggressive_boosts_with_looser_threshold(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"
    profile_dir = tmp_path / "profiles"
    profile_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        profile_dir / "aggressive.json",
        {
            "boost_conditions": {
                "feedback_applied_streak_min": 2,
                "health_green_streak_min": 2,
                "drift_7d_lt": 0.2,
                "weight_delta_std_7d_lt": 0.03,
            },
            "targets": {"boost": {"beta": 0.1}},
            "ranges": {"beta_max": 0.1},
        },
    )

    _write_jsonl(
        history,
        [
            {
                "date": "2026-02-18",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.14,
                "decision_trace_weight_delta": {"drift_variance": 0.005},
            },
            {
                "date": "2026-02-19",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.12,
                "decision_trace_weight_delta": {"drift_variance": 0.003},
            },
        ],
    )
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": []})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        profile="aggressive",
        profile_dir=profile_dir,
        output_json=out,
    )
    assert d["profile"] == "aggressive"
    assert d["mode"] == "boost"
    assert abs(float(d["targets"]["beta"]) - 0.1) < 1e-9
