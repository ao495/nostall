from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.scheduler.build_scheduler_plan import build_scheduler_plan


def _write_common_inputs(tmp_path: Path, *, failed: int) -> tuple[Path, Path, Path, Path, Path, Path]:
    status = tmp_path / "scheduler_status.json"
    heal = tmp_path / "scheduler_heal_result.json"
    history = tmp_path / "scheduler_history.jsonl"
    zero = tmp_path / "zero_api_daily_stats.json"
    longi = tmp_path / "kernel_longitudinal_stats.json"
    out = tmp_path / "scheduler_plan.json"

    status.write_text(json.dumps({"summary": {"failed": failed}, "tasks": []}), encoding="utf-8")
    heal.write_text(json.dumps({"summary": {"retry_failed": 0}}), encoding="utf-8")
    zero.write_text(json.dumps({"match_rate": 0.75}), encoding="utf-8")
    longi.write_text(
        json.dumps(
            {
                "drift": {"variance": [0.04]},
                "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
                "revision": {"applied": [0], "rejected": [0], "hold": [0]},
            }
        ),
        encoding="utf-8",
    )
    return status, heal, history, zero, longi, out


def test_scheduler_plan_tuning_guard_blocks_on_failures(tmp_path: Path) -> None:
    status, heal, history, zero, longi, out = _write_common_inputs(tmp_path, failed=1)
    history.write_text(
        '{"date":"2026-02-18","failure_count":0,"heal_success":1,"decision_trace_final_shift_minutes":0,"decision_trace_drift_sensor":0.1,"decision_trace_variance_sensor":0.1,"decision_trace_contradiction_sensor":0.1,"decision_trace_components":{"drift_variance":0.2,"match_rate":0.1,"role_ratio_diff":0.1,"revision_recent":0.1,"failure_count_recent":0.0}}\n',
        encoding="utf-8",
    )
    weights_state = tmp_path / "scheduler_weights.json"

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        weights_state_json=weights_state,
        output_json=out,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    wu = payload["decision_trace"]["weight_update"]
    assert wu["applied"] is False
    assert wu["reason"] == "guard_recent_failures"
    assert wu["old"] == wu["new"]
    assert wu["alpha_old"] == wu["alpha_new"]
    assert wu["alpha_reason"] == "guard_fail_day"


def test_scheduler_plan_tuning_updates_weights_when_stable(tmp_path: Path) -> None:
    status, heal, history, zero, longi, out = _write_common_inputs(tmp_path, failed=0)
    history.write_text(
        "\n".join(
            [
                '{"date":"2026-02-17","failure_count":0,"heal_success":1,"decision_trace_final_shift_minutes":0,"decision_trace_drift_sensor":0.20,"decision_trace_variance_sensor":0.16,"decision_trace_contradiction_sensor":0.11,"decision_trace_components":{"drift_variance":0.30,"match_rate":0.10,"role_ratio_diff":0.10,"revision_recent":0.10,"failure_count_recent":0.00}}',
                '{"date":"2026-02-18","failure_count":0,"heal_success":1,"decision_trace_final_shift_minutes":0,"decision_trace_drift_sensor":0.18,"decision_trace_variance_sensor":0.15,"decision_trace_contradiction_sensor":0.10,"decision_trace_components":{"drift_variance":0.25,"match_rate":0.08,"role_ratio_diff":0.08,"revision_recent":0.10,"failure_count_recent":0.00}}',
                '{"date":"2026-02-19","failure_count":0,"heal_success":1,"decision_trace_final_shift_minutes":0,"decision_trace_drift_sensor":0.15,"decision_trace_variance_sensor":0.12,"decision_trace_contradiction_sensor":0.08,"decision_trace_components":{"drift_variance":0.20,"match_rate":0.06,"role_ratio_diff":0.07,"revision_recent":0.08,"failure_count_recent":0.00}}',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    weights_state = tmp_path / "scheduler_weights.json"

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        weights_state_json=weights_state,
        output_json=out,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    trace = payload["decision_trace"]
    wu = trace["weight_update"]
    assert wu["applied"] is True
    assert wu["reason"] == "history_success_alignment"
    assert wu["alpha_reason"] == "stable_low_drift_low_delta"
    assert "old" in wu and "new" in wu
    deltas = {k: round(wu["new"][k] - wu["old"][k], 6) for k in wu["old"].keys()}
    assert any(abs(v) > 0 for v in deltas.values())
    assert abs(sum(trace["weights"].values()) - 1.0) < 1e-6
    assert weights_state.exists()


def test_scheduler_plan_alpha_decreases_when_unstable(tmp_path: Path) -> None:
    status, heal, history, zero, longi, out = _write_common_inputs(tmp_path, failed=0)
    # Force unstable by high drift variance from longitudinal input.
    longi.write_text(
        json.dumps(
            {
                "drift": {"variance": [0.25]},
                "role_ratios": {"explorer": [0.34], "stabilizer": [0.33], "evaluator": [0.33]},
                "revision": {"applied": [0], "rejected": [0], "hold": [0]},
            }
        ),
        encoding="utf-8",
    )
    history.write_text(
        '{"date":"2026-02-19","failure_count":0,"heal_success":1,"decision_trace_final_shift_minutes":0,"decision_trace_drift_sensor":0.15,"decision_trace_variance_sensor":0.12,"decision_trace_contradiction_sensor":0.08,"decision_trace_components":{"drift_variance":0.20,"match_rate":0.06,"role_ratio_diff":0.07,"revision_recent":0.08,"failure_count_recent":0.00},"decision_trace_weight_delta":{"drift_variance":0.0300}}\n',
        encoding="utf-8",
    )
    weights_state = tmp_path / "scheduler_weights.json"
    weights_state.write_text(
        json.dumps({"weights": {"drift_variance": 0.42, "match_rate": 0.18, "role_ratio_diff": 0.12, "revision_recent": 0.16, "failure_count_recent": 0.12}, "alpha": 0.05}),
        encoding="utf-8",
    )

    build_scheduler_plan(
        status_json=status,
        heal_json=heal,
        history_jsonl=history,
        zero_api_json=zero,
        longitudinal_json=longi,
        weights_state_json=weights_state,
        output_json=out,
    )
    payload = json.loads(out.read_text(encoding="utf-8"))
    wu = payload["decision_trace"]["weight_update"]
    assert wu["alpha_reason"] == "unstable_high_drift_or_delta"
    assert wu["alpha_new"] < wu["alpha_old"]
