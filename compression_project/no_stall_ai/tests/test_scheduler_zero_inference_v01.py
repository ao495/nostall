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
build_scheduler_history = _load_symbol(
    "no_stall/scheduler/build_scheduler_history.py",
    "no_stall_ai.no_stall.scheduler.build_scheduler_history",
    "build_scheduler_history",
)


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def test_scheduler_zero_inference_flow_into_plan_and_history(tmp_path: Path) -> None:
    status_json = tmp_path / "status.json"
    heal_json = tmp_path / "heal.json"
    zero_api_json = tmp_path / "zero_api.json"
    longitudinal_json = tmp_path / "longi.json"
    loop_result_json = tmp_path / "loop_result.json"
    plan_json = tmp_path / "plan.json"
    history_jsonl = tmp_path / "history.jsonl"
    apply_json = tmp_path / "apply.json"
    mini_feedback_json = tmp_path / "mini_feedback.json"
    mini_trace_health_json = tmp_path / "mini_trace_health.json"
    evolution_control_json = tmp_path / "evolution_control.json"
    causal_evolution_jsonl = tmp_path / "causal_evolution.jsonl"

    _write_json(status_json, {"summary": {"failed": 0}, "tasks": []})
    _write_json(heal_json, {"summary": {"retry_failed": 0, "retried": 0, "retry_success": 0}})
    _write_json(zero_api_json, {"match_rate": 0.72})
    _write_json(longitudinal_json, {"drift": {"variance": [0.03]}, "role_ratios": {}, "revision": {}})
    _write_json(
        loop_result_json,
        {
            "row": {
                "zero_inference": {
                    "sensors": {
                        "drift": 0.22,
                        "coherence": 0.88,
                        "stability": 0.81,
                    }
                },
                "zero_inference_refine_summary": {
                    "iterations": 3,
                    "initial_drift": 0.42,
                    "final_drift": 0.22,
                    "drift_delta": 0.20,
                    "drift_ratio": 0.5238,
                },
            }
        },
    )
    _write_json(apply_json, {"summary": {"applied_count": 0}, "decision": "hold"})
    _write_json(mini_feedback_json, {"applied": False})
    _write_json(mini_trace_health_json, {"ok": True, "errors": [], "warnings": []})
    _write_json(evolution_control_json, {"signals": {}, "trend": {}, "targets": {}})
    causal_evolution_jsonl.write_text("", encoding="utf-8")

    out_plan = build_scheduler_plan(
        status_json=status_json,
        heal_json=heal_json,
        history_jsonl=history_jsonl,
        zero_api_json=zero_api_json,
        longitudinal_json=longitudinal_json,
        output_json=plan_json,
        civilization_loop_result_json=loop_result_json,
    )
    assert out_plan == plan_json
    plan = json.loads(plan_json.read_text(encoding="utf-8"))
    dt = plan.get("decision_trace", {})
    assert float(dt.get("zero_drift", -1.0)) >= 0.0
    assert float(dt.get("zero_coherence", -1.0)) >= 0.0
    assert float(dt.get("zero_stability", -1.0)) >= 0.0
    assert float(dt.get("heal_priority", 0.0)) > 0.0
    assert int(dt.get("refine_iterations", 0)) >= 1
    assert float(dt.get("drift_initial", -1.0)) >= 0.0
    assert float(dt.get("drift_final", -1.0)) >= 0.0
    assert float(dt.get("drift_delta", 0.0)) != 0.0

    out_history = build_scheduler_history(
        status_json=status_json,
        heal_json=heal_json,
        plan_json=plan_json,
        apply_json=apply_json,
        mini_feedback_json=mini_feedback_json,
        mini_trace_health_json=mini_trace_health_json,
        evolution_control_json=evolution_control_json,
        causal_evolution_log_jsonl=causal_evolution_jsonl,
        civilization_loop_result_json=loop_result_json,
        history_jsonl=history_jsonl,
        keep_days=14,
    )
    assert out_history == history_jsonl
    rows = [json.loads(x) for x in history_jsonl.read_text(encoding="utf-8").splitlines() if x.strip()]
    latest = rows[-1]
    assert "zero_drift" in latest
    assert "zero_coherence" in latest
    assert "zero_stability" in latest
    assert "zero_heal_priority" in latest
    assert "refine_iterations" in latest
    assert "drift_initial" in latest
    assert "drift_final" in latest
    assert "drift_delta" in latest
    assert "drift_ratio" in latest
