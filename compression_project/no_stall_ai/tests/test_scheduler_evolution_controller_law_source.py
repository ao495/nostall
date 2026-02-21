from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def test_law_template_external_spike_sets_risk_flag(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    # 7d average ~= 0.10
    rows = []
    for i in range(7):
        rows.append(
            {
                "date": f"2026-02-1{i}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.10,
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "mini_feedback_law_template_external_ratio": 0.10,
            }
        )
    _write_jsonl(history, rows)
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(
        feedback,
        {
            "guard_reasons": [],
            "law_template_source_summary": {"latest_source": "external", "external_ratio": 0.45},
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
    assert "law_template_external_spike" in d["risk_flags"]


def test_law_dependency_classification_uses_14d_ratio(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    rows = []
    for i in range(14):
        rows.append(
            {
                "date": f"2026-02-{i+1:02d}",
                "mini_feedback_applied": True,
                "mini_health_class": "green",
                "decision_trace_drift_sensor": 0.10,
                "decision_trace_weight_delta": {"drift_variance": 0.001},
                "mini_feedback_law_template_external_ratio": 0.90,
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
    assert d["trend"]["law_dependency"] == "external-dominant"


def test_law_source_missing_data_falls_back_safely(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"

    _write_jsonl(history, [{"date": "2026-02-19", "mini_feedback_applied": False, "mini_health_class": "green"}])
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": []})  # no source summary
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})

    d = evaluate_evolution_control(
        history_jsonl=history,
        mini_trace_health_json=health,
        mini_feedback_json=feedback,
        weights_state_json=weights,
        prev_decision_json=out,
        output_json=out,
    )
    assert "trend" in d
    assert d["trend"]["law_dependency"] in {"internal-stable", "mixed", "external-dominant"}
    assert d["signals"]["law_template_source_latest"] in {"internal", "external"}
    assert isinstance(d["signals"]["law_template_external_ratio_7d_avg"], float)

