from __future__ import annotations

import importlib.util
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
    if "no_stall_ai.no_stall.zero_inference" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall.zero_inference")
        pkg.__path__ = [str(base / "no_stall" / "zero_inference")]
        sys.modules["no_stall_ai.no_stall.zero_inference"] = pkg

    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


refine_zero_inference_v01 = _load_symbol(
    "no_stall/zero_inference/zero_inference_refiner_v01.py",
    "no_stall_ai.no_stall.zero_inference.zero_inference_refiner_v01",
    "refine_zero_inference_v01",
)


def test_refiner_runs_multi_pass_and_builds_summary() -> None:
    drifts = [0.3, 0.24, 0.2]

    def _builder(_payload):
        d = drifts.pop(0)
        return {
            "input": {"surface": "refined-surface", "hints": ["python"]},
            "sensors": {"drift": d, "coherence": 0.8, "stability": 0.7},
            "fusion": {"trace": {"best_mini": "logic_mini"}},
        }

    result = refine_zero_inference_v01("input text", max_loops=3, drift_eps=0.01, builder=_builder)
    assert result["version"] == "v0.1"
    assert len(result["history"]) == 3
    assert result["summary"]["iterations"] == 3
    assert result["summary"]["initial_drift"] == 0.3
    assert result["summary"]["final_drift"] == 0.2
    assert result["summary"]["drift_delta"] == 0.1


def test_refiner_stops_when_drift_change_is_small() -> None:
    drifts = [0.25, 0.241, 0.22]

    def _builder(_payload):
        d = drifts.pop(0)
        return {
            "input": {"surface": "surface-pass", "hints": []},
            "sensors": {"drift": d, "coherence": 0.7, "stability": 0.6},
            "fusion": {"trace": {"best_mini": "structure_mini"}},
        }

    result = refine_zero_inference_v01("input text", max_loops=5, drift_eps=0.02, builder=_builder)
    # 0.25 -> 0.241 の変化は 0.009 なので early stop
    assert len(result["history"]) == 2
    assert result["summary"]["iterations"] == 2
