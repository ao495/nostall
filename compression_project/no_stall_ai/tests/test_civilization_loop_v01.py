from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path


def _load_symbol(module_relpath: str, module_name: str, symbol_name: str):
    base = Path(__file__).resolve().parents[1]
    module_path = base / module_relpath
    if "no_stall_ai" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai")
        pkg.__path__ = [str(base)]
        sys.modules["no_stall_ai"] = pkg
    if "no_stall_ai.no_stall" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall")
        pkg.__path__ = [str(base / "no_stall")]
        sys.modules["no_stall_ai.no_stall"] = pkg
    if "no_stall_ai.no_stall.loop" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall.loop")
        pkg.__path__ = [str(base / "no_stall" / "loop")]
        sys.modules["no_stall_ai.no_stall.loop"] = pkg

    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


run_civilization_loop_v01 = _load_symbol(
    "no_stall/loop/run_civilization_loop_v01.py",
    "no_stall_ai.no_stall.loop.run_civilization_loop_v01",
    "run_civilization_loop_v01",
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _base_explore_payload() -> dict:
    return {
        "views": ["abstract", "implementation", "counterexample"],
        "global": {
            "global_c_index": 0.68,
            "flags": {"fallback_used": False},
            "fuse_details": {"dropped_views": []},
        },
    }


def _base_reinforce_payload() -> dict:
    return {
        "latest_global_c_index": 0.71,
        "fallback_rate": 0.1,
        "avg_dropped_views_count": 0.0,
    }


def test_civilization_loop_normal_cycle(tmp_path: Path) -> None:
    state = tmp_path / "loop_state_v01.json"
    history = tmp_path / "loop_history_v01.jsonl"
    explore = tmp_path / "parallel_cycle_report_v02.json"
    reinforce = tmp_path / "parallel_mini_reinforcement_dashboard_v02.json"
    output = tmp_path / "loop_result_v01.json"

    _write_json(explore, _base_explore_payload())
    _write_json(reinforce, _base_reinforce_payload())

    result = run_civilization_loop_v01(
        state_path=str(state),
        history_path=str(history),
        explore_json=str(explore),
        reinforce_json=str(reinforce),
        output_json=str(output),
        return_dict=True,
    )
    assert isinstance(result, dict)
    assert result["status"] == "success"
    assert result["safe_mode"] is False
    assert result["plan"]["mode"] in {"normal", "risk_taking"}
    assert "structural_evolution" in result["row"]
    assert result["row"]["structural_evolution"]["structural_version"] == "v0.1"
    assert "knowledge_evolution" in result["row"]
    assert result["row"]["knowledge_evolution"]["knowledge_version"] == "v0.1"
    assert "goal_evolution" in result["row"]
    assert result["row"]["goal_evolution"]["goal_version"] == "v0.1"
    assert "zero_drift" in result["row"]["goal_evolution"]
    assert "zero_coherence" in result["row"]["goal_evolution"]
    assert "zero_stability" in result["row"]["goal_evolution"]
    assert "zero_inference" in result["row"]
    assert result["row"]["zero_inference"]["version"] == "v0.1"
    assert "sensors" in result["row"]["zero_inference"]
    assert "fusion" in result["row"]["zero_inference"]
    assert "zero_inference_refine_history" in result["row"]
    assert isinstance(result["row"]["zero_inference_refine_history"], list)
    assert "zero_inference_refine_summary" in result["row"]
    assert result["row"]["zero_inference_refine_summary"]["iterations"] >= 1
    assert "reasoning_tracks" in result["row"]
    assert result["row"]["reasoning_tracks"]["adopted"] in {"zero_inference", "conventional"}
    assert "drift_gap" in result["row"]["reasoning_tracks"]

    state_payload = json.loads(state.read_text(encoding="utf-8"))
    assert state_payload["cycle_id"] == 1
    assert state_payload["last_status"] == "success"
    assert history.exists()
    assert output.exists()


def test_civilization_loop_safe_mode_transition(tmp_path: Path) -> None:
    state = tmp_path / "loop_state_v01.json"
    history = tmp_path / "loop_history_v01.jsonl"
    explore = tmp_path / "parallel_cycle_report_v02.json"
    reinforce = tmp_path / "parallel_mini_reinforcement_dashboard_v02.json"

    reinforce_payload = _base_reinforce_payload()
    reinforce_payload["fallback_rate"] = 0.8

    _write_json(explore, _base_explore_payload())
    _write_json(reinforce, reinforce_payload)

    result = run_civilization_loop_v01(
        state_path=str(state),
        history_path=str(history),
        explore_json=str(explore),
        reinforce_json=str(reinforce),
        return_dict=True,
    )
    assert isinstance(result, dict)
    assert result["status"] == "safe_mode"
    assert result["safe_mode"] is True
    assert result["plan"]["mode"] == "halt"
    assert result["row"]["structural_evolution"]["mode"] == "hold"
    assert result["row"]["knowledge_evolution"]["mode"] == "hold_knowledge"
    assert result["row"]["goal_evolution"]["mode"] == "hold_goal"
    assert result["row"]["zero_inference"]["version"] == "v0.1"
    assert result["row"]["zero_inference_refine_summary"]["iterations"] >= 1
    assert result["row"]["reasoning_tracks"]["adopted"] in {"zero_inference", "conventional"}


def test_civilization_loop_history_append_required_keys(tmp_path: Path) -> None:
    state = tmp_path / "loop_state_v01.json"
    history = tmp_path / "loop_history_v01.jsonl"
    explore = tmp_path / "parallel_cycle_report_v02.json"
    reinforce = tmp_path / "parallel_mini_reinforcement_dashboard_v02.json"

    _write_json(explore, _base_explore_payload())
    _write_json(reinforce, _base_reinforce_payload())

    run_civilization_loop_v01(
        state_path=str(state),
        history_path=str(history),
        explore_json=str(explore),
        reinforce_json=str(reinforce),
        return_dict=True,
    )
    run_civilization_loop_v01(
        state_path=str(state),
        history_path=str(history),
        explore_json=str(explore),
        reinforce_json=str(reinforce),
        return_dict=True,
    )

    rows = [json.loads(line) for line in history.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 2
    latest = rows[-1]
    assert latest["cycle_id"] == 2
    for key in ["cycle_id", "explore", "reinforce", "plan", "status", "safe_mode"]:
        assert key in latest
    assert "structural_evolution" in latest
    assert "knowledge_evolution" in latest
    assert "goal_evolution" in latest
    assert "zero_inference" in latest
    assert "zero_inference_refine_history" in latest
    assert "zero_inference_refine_summary" in latest
    assert "reasoning_tracks" in latest
