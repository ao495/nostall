"""Mini selection helpers for structure-aware registry routing."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from .mini_factory import MiniFactory


def select_best_structure_mini(
    factory: MiniFactory,
    intent: str,
    weights: Optional[Mapping[str, float]] = None,
    strategy_mode: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    """Return best registry mini under structure-aware scoring."""
    return factory.select_best_from_registry(
        intent=intent,
        weights=weights,
        strategy_mode=strategy_mode,
    )


def select_best_mini_id(
    factory: MiniFactory,
    intent: str,
    weights: Optional[Mapping[str, float]] = None,
    strategy_mode: Optional[str] = None,
) -> Optional[str]:
    """Convenience helper that returns only selected mini_id."""
    result = select_best_structure_mini(
        factory=factory,
        intent=intent,
        weights=weights,
        strategy_mode=strategy_mode,
    )
    if not result:
        return None
    mini = result.get("mini")
    metadata = getattr(mini, "metadata", {}) if mini is not None else {}
    mini_id = metadata.get("mini_id")
    if isinstance(mini_id, str) and mini_id:
        return mini_id
    return result.get("mini_name")
