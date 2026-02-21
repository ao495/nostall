from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path


def _load_symbol(module_filename: str, symbol_name: str):
    base = Path(__file__).resolve().parents[1]
    minis_dir = base / "no_stall" / "minis"
    # Create a minimal package context so relative imports work without
    # importing no_stall/minis/__init__.py (which has heavy side effects).
    if "no_stall_ai" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai")
        pkg.__path__ = [str(base)]
        sys.modules["no_stall_ai"] = pkg
    if "no_stall_ai.no_stall" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall")
        pkg.__path__ = [str(base / "no_stall")]
        sys.modules["no_stall_ai.no_stall"] = pkg
    if "no_stall_ai.no_stall.minis" not in sys.modules:
        pkg = types.ModuleType("no_stall_ai.no_stall.minis")
        pkg.__path__ = [str(minis_dir)]
        sys.modules["no_stall_ai.no_stall.minis"] = pkg

    module_path = base / "no_stall" / "minis" / module_filename
    module_qualname = f"no_stall_ai.no_stall.minis.{module_filename.replace('.py', '')}"
    spec = importlib.util.spec_from_file_location(module_qualname, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_qualname] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


compute_c_index_v01 = _load_symbol("c_index_v01.py", "compute_c_index_v01")
run_mini_cycle_v01 = _load_symbol("cycle_orchestrator_v01.py", "run_mini_cycle_v01")
generate_problems_v01 = _load_symbol("problem_generator_mini_v01.py", "generate_problems_v01")


def test_problem_generator_emits_expected_kinds() -> None:
    observation = {
        "drift_likelihood": 0.72,
        "contradiction_count": 2,
        "unresolved_topics": ["threshold calibration"],
        "anomaly_flags": ["std_spike"],
    }
    problems = generate_problems_v01(observation, max_items=4)
    kinds = {p.get("kind") for p in problems}
    assert "drift_control" in kinds
    assert "contradiction_resolution" in kinds
    assert len(problems) <= 4


def test_cycle_orchestrator_updates_generation_and_state() -> None:
    observation = {
        "drift_likelihood": 0.65,
        "contradiction_count": 3,
        "unresolved_topics": ["merge policy"],
        "safe_mode": False,
    }
    record = run_mini_cycle_v01(observation, generation=10, max_problems=3)
    assert record["generation_before"] == 10
    assert record["generation_after"] == 11
    assert "problems" in record and isinstance(record["problems"], list)
    assert "solutions" in record and isinstance(record["solutions"], list)
    assert record["after"]["drift_likelihood"] <= record["before"]["drift_likelihood"]
    assert record["after"]["contradiction_count"] >= 0


def test_c_index_is_bounded_and_has_components() -> None:
    records = [
        {
            "before": {"drift_likelihood": 0.7, "contradiction_count": 3},
            "after": {"drift_likelihood": 0.6, "contradiction_count": 2},
            "solutions": [{"confidence": 0.70}, {"confidence": 0.62}],
        },
        {
            "before": {"drift_likelihood": 0.6, "contradiction_count": 2},
            "after": {"drift_likelihood": 0.55, "contradiction_count": 1},
            "solutions": [{"confidence": 0.58}, {"confidence": 0.51}],
        },
    ]
    result = compute_c_index_v01(records)
    assert 0.0 <= result["c_index"] <= 1.0
    assert "components" in result
    assert result["sample_count"] == 2
