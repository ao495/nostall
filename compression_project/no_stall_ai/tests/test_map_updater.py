from __future__ import annotations

import json
from pathlib import Path

from nostall_os.map_layer import map_router
from nostall_os.map_layer.map_updater import update_map_from_parallel


def test_update_map_success_increments_xp_and_success(tmp_path: Path, monkeypatch) -> None:
    map_path = tmp_path / "map_state.json"
    state = {
        "nodes": {"draft_ok": {"pass_count": 0, "node_xp": 0}, "build_code": {"pass_count": 0, "node_xp": 0}},
        "paths": {"draft_ok -> build_code": {"xp": 0, "success": 0, "fail": 0}},
        "danger_zones": {},
        "weights": {"importance": 1.0, "goal": 0.5, "danger": 0.8},
        "goal": "done",
    }
    map_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(map_router, "MAP_STATE_PATH", map_path)

    updated = update_map_from_parallel(
        [{"route": "draft_ok -> build_code", "success": True, "drift": False, "fail_reason": None}]
    )

    entry = updated["paths"]["draft_ok -> build_code"]
    assert entry["xp"] == 1
    assert entry["success"] == 1
    assert entry["fail"] == 0
    assert entry["success_rate"] == 1.0
    node = updated["nodes"]["build_code"]
    assert node["pass_count"] == 1
    assert node["node_xp"] == 1
    assert node["node_quality_score"] == 1.0
    assert 0.0 <= node["node_importance"] <= 1.0
    assert 0.0 <= node["node_importance_final"] <= 1.0
    assert 0.0 <= node["goal_proximity_score"] <= 1.0
    assert "goal_distance_hops" in node
    assert 0.0 <= node["danger_level"] <= 1.0
    assert "weights" in updated
    assert "weights_history" in updated
    assert isinstance(updated["weights_history"], list)
    assert len(updated["weights_history"]) >= 1
    assert -1.0 <= updated["last_reward"] <= 1.0
    assert "reward" in updated["weights_history"][-1]
    assert "reward_detail" in updated["weights_history"][-1]
    assert "last_reward_detail" in updated
    assert isinstance(updated["last_reward_detail"], dict)
    assert "success" in updated["last_reward_detail"]
    assert "drift_penalty" in updated["last_reward_detail"]
    assert 0.1 <= updated["weights"]["importance"] <= 2.0
    assert 0.1 <= updated["weights"]["goal"] <= 2.0
    assert 0.1 <= updated["weights"]["danger"] <= 2.0


def test_update_map_failure_marks_danger_and_drift(tmp_path: Path, monkeypatch) -> None:
    map_path = tmp_path / "map_state.json"
    state = {
        "nodes": {"build_code": {}, "test_run": {}, "done": {}},
        "paths": {"build_code -> test_run": {"xp": 0, "success": 0, "fail": 0}},
        "danger_zones": {},
        "weights": {"importance": 1.0, "goal": 0.5, "danger": 0.8},
        "goal": "done",
    }
    map_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(map_router, "MAP_STATE_PATH", map_path)

    updated = update_map_from_parallel(
        [
            {
                "route": "build_code -> test_run",
                "success": False,
                "drift": True,
                "fail_reason": "timeout",
            }
        ]
    )

    entry = updated["paths"]["build_code -> test_run"]
    assert entry["xp"] == 0
    assert entry["success"] == 0
    assert entry["fail"] == 1
    assert entry["success_rate"] == 0.0

    danger = updated["danger_zones"]["build_code -> test_run"]
    assert danger["fail_count"] == 1
    assert danger["last_fail_reason"] == "timeout"
    assert danger["drift"] is True
    node = updated["nodes"]["test_run"]
    assert node["pass_count"] == 1
    assert node["node_xp"] == 0
    assert node["node_quality_score"] == 0.0
    assert 0.0 <= node["node_importance"] <= 1.0
    assert 0.0 <= node["node_importance_final"] <= 1.0
    assert 0.0 <= node["goal_proximity_score"] <= 1.0
    assert "goal_distance_hops" in node
    assert 0.0 <= node["danger_level"] <= 1.0


def test_goal_proximity_score_higher_near_goal(tmp_path: Path, monkeypatch) -> None:
    map_path = tmp_path / "map_state.json"
    state = {
        "nodes": {"start": {}, "mid": {}, "done": {}},
        "paths": {
            "start -> mid": {"xp": 0, "success": 0, "fail": 0},
            "mid -> done": {"xp": 0, "success": 0, "fail": 0},
        },
        "danger_zones": {},
        "weights": {"importance": 1.0, "goal": 0.5, "danger": 0.8},
        "goal": "done",
    }
    map_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(map_router, "MAP_STATE_PATH", map_path)

    updated = update_map_from_parallel(
        [{"route": "start -> mid", "success": True, "drift": False, "fail_reason": None}]
    )
    assert updated["nodes"]["done"]["goal_distance_hops"] == 0
    assert updated["nodes"]["mid"]["goal_distance_hops"] == 1
    assert updated["nodes"]["done"]["goal_proximity_score"] >= updated["nodes"]["mid"]["goal_proximity_score"]
