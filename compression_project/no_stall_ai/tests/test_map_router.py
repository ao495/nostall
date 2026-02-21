from __future__ import annotations

import json
from pathlib import Path

from nostall_os.map_layer.map_router import choose_best_path, get_next_node, load_map


def test_load_map_reads_json(tmp_path: Path) -> None:
    path = tmp_path / "map_state.json"
    path.write_text(json.dumps({"goal": "done", "paths": {}}, ensure_ascii=False), encoding="utf-8")
    payload = load_map(path)
    assert payload["goal"] == "done"


def test_choose_best_path_prefers_xp_and_avoids_danger() -> None:
    candidates = [
        {"route": "a -> b", "next_node": "b", "xp": 5, "fail": 0},
        {"route": "a -> c", "next_node": "c", "xp": 10, "fail": 1},
    ]
    picked = choose_best_path(candidates, {"a -> c": {"drift_rate": 0.5}})
    assert picked is not None
    assert picked["next_node"] == "b"


def test_get_next_node_uses_paths_then_fallback(tmp_path: Path) -> None:
    payload = {
        "goal": "done",
        "paths": {"start -> spec_complete": {"xp": 1, "success": 0, "fail": 0}},
        "fallback": {"build_fail": "spec_complete"},
        "stable_points": ["spec_complete"],
    }
    path = tmp_path / "map_state.json"
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")

    assert get_next_node("start", goal="done", map_path=path) == "spec_complete"
    assert get_next_node("build_code", goal="done", map_path=path) == "spec_complete"


def test_choose_best_path_prefers_higher_importance_destination() -> None:
    candidates = [
        {"route": "a -> b", "next_node": "b", "xp": 3, "success": 2, "fail": 0},
        {"route": "a -> c", "next_node": "c", "xp": 3, "success": 2, "fail": 0},
    ]
    nodes = {
        "b": {"node_importance": 0.2},
        "c": {"node_importance": 0.9},
    }
    picked = choose_best_path(candidates, {}, nodes=nodes)
    assert picked is not None
    assert picked["next_node"] == "c"
