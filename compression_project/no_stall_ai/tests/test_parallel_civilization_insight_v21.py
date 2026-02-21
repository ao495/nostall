from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_parallel_civilization_insight_v21 import (
    build_parallel_civilization_insight_v21,
)


def test_parallel_civilization_insight_v21_builds_metrics(tmp_path: Path) -> None:
    state = tmp_path / "convergence_parallel_civilization_state_v20.json"
    compare = tmp_path / "convergence_parallel_compare_v20.json"
    out = tmp_path / "convergence_parallel_civilization_insight_v21.json"

    state.write_text(
        json.dumps(
            {
                "version": "v2.0",
                "generation": 3,
                "population_size": 6,
                "branches": {
                    "B001": {"traits": {"name": "a", "depth_heavy": True, "reset_heavy": False, "conservative": False}, "weight": 0.9, "runs": 5, "selected": 4, "avg_score": 0.8},
                    "B002": {"traits": {"name": "a", "depth_heavy": True, "reset_heavy": False, "conservative": False}, "weight": 0.4, "runs": 4, "selected": 1, "avg_score": 0.6},
                    "B003": {"traits": {"name": "b", "depth_heavy": False, "reset_heavy": True, "conservative": False}, "weight": 0.3, "runs": 0, "selected": 0, "avg_score": 0.0},
                    "B004": {"traits": {"name": "c", "depth_heavy": False, "reset_heavy": False, "conservative": True}, "weight": 0.2, "runs": 0, "selected": 0, "avg_score": 0.0},
                    "B005": {"traits": {"name": "d", "depth_heavy": False, "reset_heavy": False, "conservative": False}, "weight": 0.2, "runs": 0, "selected": 0, "avg_score": 0.0},
                    "B006": {"traits": {"name": "e", "depth_heavy": False, "reset_heavy": False, "conservative": False}, "weight": 0.2, "runs": 0, "selected": 0, "avg_score": 0.0},
                },
                "driver_affinity": {"variance_up": {"B001": {"weight": 0.8, "hits": 3, "success": 2}}},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    compare.write_text(
        json.dumps({"civilization": {"survivor_ids": ["B001", "B002", "B003", "B004"]}}, ensure_ascii=False),
        encoding="utf-8",
    )

    build_parallel_civilization_insight_v21(
        civilization_state_json=state,
        compare_json=compare,
        output_json=out,
    )
    assert out.exists()
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("version") == "v2.1"
    metrics = payload.get("metrics", {})
    assert int(metrics.get("generation", 0)) == 3
    assert int(metrics.get("population_size", 0)) == 6
    assert int(metrics.get("survivor_count", 0)) == 4
    assert "status" in payload
    assert "recommendation" in payload
