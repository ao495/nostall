from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.scheduler_evolution_controller import evaluate_evolution_control


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")


def _base_inputs(tmp_path: Path) -> tuple[Path, Path, Path, Path, Path]:
    health = tmp_path / "mini_trace_health.json"
    feedback = tmp_path / "mini_feedback_report.json"
    weights = tmp_path / "scheduler_weights.json"
    out = tmp_path / "evolution_control_decision.json"
    log = tmp_path / "causal_evolution_log.jsonl"
    _write_json(health, {"ok": True, "warnings": [], "errors": []})
    _write_json(feedback, {"guard_reasons": [], "sensor_stability": {"latest": 0.86, "avg_7d": 0.84}})
    _write_json(weights, {"weights": {"drift_variance": 0.42}, "alpha": 0.05})
    return health, feedback, weights, out, log


def test_v30_causal_evolution_signals_and_log(tmp_path: Path) -> None:
    history = tmp_path / "scheduler_history.jsonl"
    health, feedback, weights, out, log = _base_inputs(tmp_path)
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
                "evolution_causal_score_latest": 0.08 + (i * 0.025),
                "evolution_causal_delta_rate": 0.004 + (i * 0.001),
                "evolution_reasoning_stability_latest": 0.45 + (i * 0.04),
                "evolution_causal_confidence": 0.90,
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
        causal_evolution_log_jsonl=log,
    )

    assert "causal_speed_factor" in d["signals"]
    assert "causal_evolution_bias" in d["signals"]
    assert isinstance(d["signals"].get("causal_vector", {}), dict)
    assert float(d["signals"]["causal_speed_factor"]) > 0.0
    assert log.exists()
    logged = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(logged) >= 1
    assert "causal_speed_factor" in logged[-1]
