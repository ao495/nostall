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


select_evolution_strategy_v04 = _load_symbol(
    "no_stall/loop/evolution_strategy_v04.py",
    "no_stall_ai.no_stall.loop.evolution_strategy_v04",
    "select_evolution_strategy_v04",
)


def _row(c_index: float, fallback_rate: float, dropped: int, correction: bool = False) -> dict:
    return {
        "explore": {"dropped_views_count": dropped},
        "reinforce": {"latest_global_c_index": c_index, "fallback_rate": fallback_rate},
        "correction": {"triggered": correction},
    }


def test_day4_strategy_expansion_when_cindex_long_up() -> None:
    history = [
        _row(0.52, 0.10, 0, correction=False),
        _row(0.59, 0.09, 0, correction=False),
        _row(0.64, 0.08, 0, correction=False),
        _row(0.69, 0.08, 0, correction=False),
    ]
    trends = {"c_index": "up", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.01, "fallback_var": 0.0, "dropped_var": 0.0}
    current = {"latest_global_c_index": 0.70, "fallback_rate": 0.08}
    evo = select_evolution_strategy_v04(history, trends, variance, current)
    assert evo["mode"] == "expansion"


def test_day4_strategy_reconstruction_when_correction_frequent() -> None:
    history = [
        _row(0.62, 0.20, 1, correction=True),
        _row(0.60, 0.22, 1, correction=True),
        _row(0.58, 0.21, 1, correction=False),
    ]
    trends = {"c_index": "down", "fallback": "up", "dropped": "flat"}
    variance = {"c_index_var": 0.04, "fallback_var": 0.02, "dropped_var": 0.5}
    current = {"latest_global_c_index": 0.58, "fallback_rate": 0.21}
    evo = select_evolution_strategy_v04(history, trends, variance, current)
    assert evo["mode"] == "reconstruction"


def test_day4_strategy_stabilization_when_variance_high() -> None:
    history = [
        _row(0.70, 0.12, 0, correction=False),
        _row(0.55, 0.15, 1, correction=False),
        _row(0.72, 0.11, 0, correction=False),
    ]
    trends = {"c_index": "flat", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.13, "fallback_var": 0.01, "dropped_var": 0.2}
    current = {"latest_global_c_index": 0.72, "fallback_rate": 0.11}
    evo = select_evolution_strategy_v04(history, trends, variance, current)
    assert evo["mode"] == "stabilization"
