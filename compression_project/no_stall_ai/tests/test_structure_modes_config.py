from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.mini_factory import MiniFactory


def test_resolve_structure_weights_uses_mode_file() -> None:
    factory = MiniFactory(learning_state={})
    weights = factory.resolve_structure_weights(strategy_mode="creative_opt")
    assert weights == {"cost": 0.3, "sigma": 0.2, "law": 0.5}


def test_resolve_structure_weights_allows_overrides() -> None:
    factory = MiniFactory(learning_state={})
    weights = factory.resolve_structure_weights(
        strategy_mode="robust_opt",
        overrides={"law": 0.9},
    )
    assert weights == {"cost": 0.4, "sigma": 0.5, "law": 0.9}


def test_resolve_structure_weights_fallback_for_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing_modes.json"
    factory = MiniFactory(learning_state={}, structure_modes_path=missing)
    weights = factory.resolve_structure_weights()
    assert weights == {"cost": 0.5, "sigma": 0.3, "law": 0.2}

