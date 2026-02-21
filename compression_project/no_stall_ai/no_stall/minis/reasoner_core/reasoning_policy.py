from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .schema import PolicyMode


def select_reasoning_policy(
    policy_mode: PolicyMode,
    structure: Dict[str, Any],
    normalized_constraints: Dict[str, Any],
) -> Tuple[str, List[str], List[str]]:
    """
    STEP 3: 推論ポリシーを決定する。
    Returns: selected_policy, candidate_policies, trace
    """
    if policy_mode != "auto":
        selected = policy_mode
        candidates = [policy_mode]
    else:
        candidates = ["structure-first", "constraint-first", "hybrid"]
        if normalized_constraints.get("safety_required"):
            candidates.insert(0, "safety-first")
        if structure.get("task_type") in {"comparison", "planning"}:
            candidates = ["structure-first", "hybrid", "constraint-first"]
        selected = candidates[0]

    trace = [
        f"selected={selected}",
        f"candidates={','.join(candidates)}",
    ]
    return selected, candidates, trace

