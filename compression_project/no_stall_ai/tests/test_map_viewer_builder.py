from __future__ import annotations

import json
from pathlib import Path

from nostall_os.map_layer import build_map_viewer as builder


def test_build_map_viewer_outputs_expected_keys(tmp_path: Path, monkeypatch) -> None:
    map_path = tmp_path / "map_state.json"
    out_path = tmp_path / "map_viewer_data.json"
    map_path.write_text(
        json.dumps(
            {
                "nodes": {
                    "start": {
                        "pass_count": 2,
                        "node_xp": 1,
                        "node_quality_score": 0.7,
                        "goal_proximity_score": 0.5,
                        "goal_distance_hops": 1,
                        "node_importance_raw": 0.4,
                        "node_importance_final": 0.52,
                        "node_importance": 0.52,
                        "danger_level": 0.1,
                    },
                    "done": {
                        "pass_count": 1,
                        "node_xp": 1,
                        "node_quality_score": 0.9,
                        "goal_proximity_score": 1.0,
                        "goal_distance_hops": 0,
                        "node_importance_raw": 0.7,
                        "node_importance_final": 0.82,
                        "node_importance": 0.82,
                        "danger_level": 0.0,
                    },
                },
                "paths": {"start -> done": {"xp": 2, "success": 1, "fail": 0, "success_rate": 1.0}},
                "danger_zones": {},
                "weights": {"importance": 1.02, "goal": 0.56, "danger": 0.83},
                "weights_history": [
                    {
                        "importance": 1.0,
                        "goal": 0.5,
                        "danger": 0.8,
                        "reward": 0.12,
                        "reward_detail": {
                            "success": 0.2,
                            "goal_progress": 0.1,
                            "goal_reached": 0.05,
                            "runtime_eff": 0.03,
                            "drift_penalty": -0.04,
                            "failure_penalty": -0.02,
                        },
                    }
                ],
                "last_reward": 0.21,
                "last_reward_detail": {
                    "success": 0.23,
                    "goal_progress": 0.11,
                    "goal_reached": 0.04,
                    "runtime_eff": 0.02,
                    "drift_penalty": -0.05,
                    "failure_penalty": -0.03,
                },
                "stable_points": ["start"],
                "goal": "done",
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(builder, "MAP_PATH", map_path)
    monkeypatch.setattr(builder, "OUT_PATH", out_path)

    output = builder.build_map_viewer()
    assert output.exists()
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert "nodes" in payload
    assert "edges" in payload
    assert "goal" in payload
    assert payload["goal"] == "done"
    assert "pass_count" in payload["nodes"][0]
    assert "node_xp" in payload["nodes"][0]
    assert "node_quality_score" in payload["nodes"][0]
    assert "goal_proximity_score" in payload["nodes"][0]
    assert "goal_distance_hops" in payload["nodes"][0]
    assert "node_importance_final" in payload["nodes"][0]
    assert "visual_score" in payload["edges"][0]
    assert "danger_level" in payload["edges"][0]
    assert "weights" in payload
    assert "weights_history" in payload
    assert "reward" in payload
    assert "reward_detail_latest" in payload
    assert "reward_detail_history" in payload
    assert isinstance(payload["reward_detail_history"], list)
