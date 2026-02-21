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
    if "no_stall_ai.no_stall.scheduler" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall.scheduler")
        pkg.__path__ = [str(base / "no_stall" / "scheduler")]
        sys.modules["no_stall_ai.no_stall.scheduler"] = pkg

    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


build_scheduler_plan = _load_symbol(
    "no_stall/scheduler/build_scheduler_plan.py",
    "no_stall_ai.no_stall.scheduler.build_scheduler_plan",
    "build_scheduler_plan",
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def test_scheduler_plan_contains_refine_trace_fields(tmp_path: Path) -> None:
    status_json = tmp_path / "status.json"
    heal_json = tmp_path / "heal.json"
    zero_api_json = tmp_path / "zero_api.json"
    longi_json = tmp_path / "longi.json"
    history_jsonl = tmp_path / "history.jsonl"
    plan_json = tmp_path / "plan.json"
    loop_result_json = tmp_path / "loop_result.json"

    _write_json(status_json, {"summary": {"failed": 0}, "tasks": []})
    _write_json(heal_json, {"summary": {"retry_failed": 0, "retried": 0, "retry_success": 0}})
    _write_json(zero_api_json, {"match_rate": 0.71})
    _write_json(longi_json, {"drift": {"variance": [0.03]}, "role_ratios": {}, "revision": {}})
    _write_json(
        loop_result_json,
        {
            "row": {
                "zero_inference": {
                    "sensors": {
                        "drift": 0.18,
                        "coherence": 0.86,
                        "stability": 0.83,
                    }
                },
                "zero_inference_refine_summary": {
                    "iterations": 3,
                    "initial_drift": 0.48,
                    "final_drift": 0.18,
                    "drift_delta": 0.30,
                    "drift_ratio": 0.375,
                },
            }
        },
    )

    build_scheduler_plan(
        status_json=status_json,
        heal_json=heal_json,
        history_jsonl=history_jsonl,
        zero_api_json=zero_api_json,
        longitudinal_json=longi_json,
        output_json=plan_json,
        civilization_loop_result_json=loop_result_json,
    )
    payload = json.loads(plan_json.read_text(encoding="utf-8"))
    inputs = payload.get("inputs", {})
    trace = payload.get("decision_trace", {})

    assert int(inputs.get("refine_iterations", 0)) == 3
    assert float(inputs.get("drift_initial", -1.0)) > float(inputs.get("drift_final", -1.0))
    assert float(inputs.get("drift_delta", 0.0)) > 0.0
    assert float(trace.get("heal_priority", 0.0)) > 1.0
