"""Strategy-level autotune utilities for StructureOS."""

from typing import Any, Dict


def auto_update_structure_modes(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    from .structure_weight_autotune import auto_update_structure_modes as _impl

    return _impl(*args, **kwargs)


def select_structure_strategy_mode(*args: Any, **kwargs: Any) -> Dict[str, Any]:
    from .mode_router import select_structure_strategy_mode as _impl

    return _impl(*args, **kwargs)


__all__ = ["auto_update_structure_modes", "select_structure_strategy_mode"]
