from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path


def _load_symbol(module_filename: str, symbol_name: str):
    base = Path(__file__).resolve().parents[1]
    minis_dir = base / "no_stall" / "minis"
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

    module_path = minis_dir / module_filename
    module_qualname = f"no_stall_ai.no_stall.minis.{module_filename.replace('.py', '')}"
    spec = importlib.util.spec_from_file_location(module_qualname, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"failed to load spec: {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_qualname] = module
    spec.loader.exec_module(module)
    return getattr(module, symbol_name)


run_parallel_cycle_v02 = _load_symbol("parallel_cycle_orchestrator_v02.py", "run_parallel_cycle_v02")


def _mock_problem_generators():
    return {
        "abstract": lambda view: {
            "view": view,
            "problem_id": "abs_0001",
            "problem_text": "抽象構造の弱点を探索せよ",
            "metadata": {"difficulty": 0.72, "expected_structure": ["tree"], "seed": 1},
        },
        "implementation": lambda view: {
            "view": view,
            "problem_id": "impl_0001",
            "problem_text": "実装の脆弱点を探せ",
            "metadata": {"difficulty": 0.66, "expected_structure": ["guard"], "seed": 2},
        },
        "counterexample": lambda view: {
            "view": view,
            "problem_id": "ce_0001",
            "problem_text": "反例を生成せよ",
            "metadata": {"difficulty": 0.70, "expected_structure": ["counter"], "seed": 3},
        },
    }


def _mock_solvers_success():
    def _solver(problem):
        return {
            "view": problem["view"],
            "problem_id": problem["problem_id"],
            "solution_text": f"{problem['view']} stable solution",
            "solution_structure": {
                "layers": 3,
                "consistency_score": 0.84,
                "contradiction": False,
            },
            "local_metrics": {"drift": 0.22, "stability": 0.88, "novelty": 0.42},
        }

    return {
        "abstract": _solver,
        "implementation": _solver,
        "counterexample": _solver,
        "drift_probe": _solver,
        "constraint_hard": _solver,
        "multiview_logic": _solver,
    }


def _mock_solvers_with_drift_spike():
    def _solver(problem):
        return {
            "view": problem["view"],
            "problem_id": problem["problem_id"],
            "solution_text": "drift spike",
            "solution_structure": {
                "layers": 2,
                "consistency_score": 0.86,
                "contradiction": False,
            },
            "local_metrics": {"drift": 0.92, "stability": 0.30, "novelty": 0.20},
        }

    return {"abstract": _solver, "implementation": _solver, "counterexample": _solver}


def _mock_solvers_with_cross_contradiction():
    def _solver(problem):
        return {
            "view": problem["view"],
            "problem_id": problem["problem_id"],
            "solution_text": "seems stable",
            "solution_structure": {
                "layers": 2,
                "consistency_score": 0.82,
                "contradiction": False,
            },
            "local_metrics": {"drift": 0.25, "stability": 0.83, "novelty": 0.44},
            "cross_contradiction": True,
        }

    return {"abstract": _solver, "multiview_logic": _solver, "constraint_hard": _solver}


def _mock_problem_generators_fail():
    return {"abstract": lambda _view: None}


def test_parallel_cycle_normal(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    result = run_parallel_cycle_v02(
        views=["abstract", "implementation", "counterexample"],
        problem_generator_configs=_mock_problem_generators(),
        solver_configs=_mock_solvers_success(),
        fuse_config={"local_drift_limit": 0.7, "min_views": 3},
        output_report_path=str(out),
        return_dict=True,
    )
    assert "global" in result
    assert result["global"]["global_c_index"] > 0.0
    assert result["global"]["flags"]["fallback_used"] is False
    assert out.exists()


def test_parallel_cycle_drift_fallback(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    result = run_parallel_cycle_v02(
        views=["abstract", "implementation", "counterexample"],
        problem_generator_configs=_mock_problem_generators(),
        solver_configs=_mock_solvers_with_drift_spike(),
        fuse_config={"local_drift_limit": 0.7, "min_views": 3},
        output_report_path=str(out),
        return_dict=True,
    )
    assert result["global"]["flags"]["fallback_used"] is True
    assert result["global"]["global_c_index"] == 0.0


def test_parallel_cycle_contradiction_fallback(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    result = run_parallel_cycle_v02(
        views=["abstract", "multiview_logic", "constraint_hard"],
        problem_generator_configs={
            "abstract": lambda view: {"view": view, "problem_id": "a1", "problem_text": "a", "metadata": {}},
            "multiview_logic": lambda view: {
                "view": view,
                "problem_id": "m1",
                "problem_text": "m",
                "metadata": {},
            },
            "constraint_hard": lambda view: {
                "view": view,
                "problem_id": "c1",
                "problem_text": "c",
                "metadata": {},
            },
        },
        solver_configs=_mock_solvers_with_cross_contradiction(),
        fuse_config={"min_views": 3, "max_cross_contradictions": 1},
        output_report_path=str(out),
        return_dict=True,
    )
    assert result["global"]["flags"]["global_instability"] is True
    assert result["global"]["flags"]["fallback_used"] is True


def test_parallel_cycle_problem_fail(tmp_path: Path) -> None:
    out = tmp_path / "report.json"
    result = run_parallel_cycle_v02(
        views=["abstract"],
        problem_generator_configs=_mock_problem_generators_fail(),
        solver_configs=_mock_solvers_success(),
        fuse_config={},
        output_report_path=str(out),
        return_dict=True,
    )
    assert result["global"]["flags"]["fallback_used"] is True

