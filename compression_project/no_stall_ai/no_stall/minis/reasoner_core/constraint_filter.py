from __future__ import annotations

from typing import Any, Dict, List, Tuple


def filter_constraints(constraints: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    STEP 2: 制約情報を正規化する。
    """
    required: List[str] = []
    forbidden: List[str] = []
    priority: List[str] = []

    if isinstance(constraints.get("required"), list):
        required = [str(v) for v in constraints["required"]]
    elif isinstance(constraints.get("required"), str):
        required = [constraints["required"]]

    if isinstance(constraints.get("forbidden"), list):
        forbidden = [str(v) for v in constraints["forbidden"]]
    elif isinstance(constraints.get("forbidden"), str):
        forbidden = [constraints["forbidden"]]

    if isinstance(constraints.get("priority"), list):
        priority = [str(v) for v in constraints["priority"]]
    elif isinstance(constraints.get("priority"), str):
        priority = [constraints["priority"]]

    safety_required = bool(constraints.get("safety_required", False))
    normalized = {
        "required": required,
        "forbidden": forbidden,
        "priority": priority,
        "safety_required": safety_required,
        "complexity_hint": "high" if len(required) + len(forbidden) >= 5 else "normal",
    }

    trace = [
        f"required={len(required)} forbidden={len(forbidden)} priority={len(priority)}",
        f"safety_required={safety_required} complexity_hint={normalized['complexity_hint']}",
    ]
    return normalized, trace

