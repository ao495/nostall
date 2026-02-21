from __future__ import annotations

from typing import Any, Dict, List, Tuple


def _build_conclusion(policy: str, objective: str, required: List[str], forbidden: List[str]) -> str:
    base = f"{objective} を達成するため、{policy} で判断しました。"
    if required:
        base += f" 必須条件: {', '.join(required[:3])}。"
    if forbidden:
        base += f" 禁止条件: {', '.join(forbidden[:3])} を回避します。"
    return base


def run_inference(
    policy: str,
    structure: Dict[str, Any],
    normalized_constraints: Dict[str, Any],
    context: Dict[str, Any],
) -> Tuple[Dict[str, Any], List[str]]:
    """
    STEP 4: policy 別の推論を実行する。
    """
    objective = structure.get("objective", "目的未定義")
    required = normalized_constraints.get("required", [])
    forbidden = normalized_constraints.get("forbidden", [])
    priority = normalized_constraints.get("priority", [])

    reasoning_table = {
        "policy": policy,
        "objective": objective,
        "priority": priority,
        "required_coverage": min(1.0, len(required) / 3.0),
        "forbidden_guard": 1.0 if forbidden else 0.6,
        "context_used": sorted(list(context.keys()))[:8],
    }

    conclusion = _build_conclusion(policy, objective, required, forbidden)
    explanation = (
        f"{policy} を選択。"
        f" required={len(required)}, forbidden={len(forbidden)}, priority={len(priority)} を反映。"
    )

    result = {
        "conclusion": conclusion,
        "explanation": explanation,
        "structured": {
            "reasoning_table": reasoning_table,
            "task_type": structure.get("task_type"),
            "hidden_conditions": structure.get("hidden_conditions", []),
        },
    }
    trace = [
        f"policy={policy}",
        f"required_coverage={reasoning_table['required_coverage']:.2f}",
        f"forbidden_guard={reasoning_table['forbidden_guard']:.2f}",
    ]
    return result, trace

