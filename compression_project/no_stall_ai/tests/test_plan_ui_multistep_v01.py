from __future__ import annotations

import json
from pathlib import Path

from no_stall.zero_inference import (
    decompose_goal_to_subgoals_v01,
    plan_ui_multistep_v01,
)


def test_decompose_goal_to_subgoals_v01_rules() -> None:
    assert decompose_goal_to_subgoals_v01("enable two factor authentication and confirm") == [
        "toggle two factor authentication",
        "save settings",
        "confirm save",
    ]
    assert decompose_goal_to_subgoals_v01("change language to Japanese and apply settings") == [
        "open general tab",
        "change language to target",
        "save settings",
        "confirm save",
    ]
    assert decompose_goal_to_subgoals_v01("ok") == ["save settings", "confirm save"]


def test_plan_ui_multistep_v01_success(monkeypatch, tmp_path: Path) -> None:
    import importlib

    m = importlib.import_module("no_stall.zero_inference.plan_ui_multistep_v01")

    def fake_plan_ui_actions_v01(*, initial_state, goal, **kwargs):
        state = dict(initial_state)
        state["last_goal"] = goal
        return {
            "plan_state": {"status": "success", "step_count": 1, "last_success_mode": "strict"},
            "final_state": state,
        }

    monkeypatch.setattr(m, "plan_ui_actions_v01", fake_plan_ui_actions_v01)
    trace_path = tmp_path / "chain_trace.jsonl"
    result = plan_ui_multistep_v01(
        initial_state={"elements": []},
        goal="enable two factor authentication and confirm",
        chain_trace_jsonl_path=trace_path,
        recovery_max_attempts=0,
    )

    assert result["status"] == "success"
    assert result["subgoals"] == ["toggle two factor authentication", "save settings", "confirm save"]
    assert trace_path.exists()
    lines = trace_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    assert json.loads(lines[-1])["subgoal"] == "confirm save"


def test_plan_ui_multistep_v01_fail_fast(monkeypatch) -> None:
    import importlib

    m = importlib.import_module("no_stall.zero_inference.plan_ui_multistep_v01")

    def fake_plan_ui_actions_v01(*, initial_state, goal, **kwargs):
        if goal == "save settings":
            return {
                "plan_state": {"status": "failed", "step_count": 2, "last_success_mode": ""},
                "final_state": dict(initial_state),
            }
        return {
            "plan_state": {"status": "success", "step_count": 1, "last_success_mode": "strict"},
            "final_state": dict(initial_state),
        }

    monkeypatch.setattr(m, "plan_ui_actions_v01", fake_plan_ui_actions_v01)
    result = plan_ui_multistep_v01(
        initial_state={"elements": []},
        goal="ok",
        recovery_max_attempts=0,
    )
    assert result["status"] == "failed"
    assert result["failed_subgoal"] == "save settings"
    assert len(result["chain_steps"]) == 1


def test_plan_ui_multistep_v01_recovery_same_subgoal_retry(monkeypatch) -> None:
    import importlib

    m = importlib.import_module("no_stall.zero_inference.plan_ui_multistep_v01")
    calls = {"save settings": 0}

    def fake_plan_ui_actions_v01(*, initial_state, goal, **kwargs):
        if goal == "save settings":
            calls["save settings"] += 1
            if calls["save settings"] == 1:
                return {
                    "plan_state": {"status": "failed", "step_count": 2, "last_success_mode": ""},
                    "final_state": dict(initial_state),
                }
        state = dict(initial_state)
        state["last_goal"] = goal
        return {
            "plan_state": {"status": "success", "step_count": 1, "last_success_mode": "strict"},
            "final_state": state,
        }

    monkeypatch.setattr(m, "plan_ui_actions_v01", fake_plan_ui_actions_v01)
    result = plan_ui_multistep_v01(
        initial_state={"elements": []},
        goal="ok",
        recovery_max_attempts=1,
    )
    assert result["status"] == "success"
    assert calls["save settings"] == 2
    assert len(result.get("recovery_events", [])) == 1
    assert result["recovery_events"][0]["policy"] == "same_subgoal_retry"
