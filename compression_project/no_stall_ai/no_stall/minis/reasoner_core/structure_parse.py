from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple


def _detect_task_type(task: str) -> str:
    lower = task.lower()
    if any(k in lower for k in ["classify", "分類", "category", "label"]):
        return "classification"
    if any(k in lower for k in ["plan", "計画", "roadmap", "設計"]):
        return "planning"
    if any(k in lower for k in ["fix", "debug", "修正", "原因"]):
        return "debug"
    if any(k in lower for k in ["compare", "比較", "選定", "choice"]):
        return "comparison"
    return "general_reasoning"


def parse_structure(task: str, constraints: Dict[str, Any], context: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    STEP 1: task を構造化する。
    """
    cleaned = re.sub(r"\s+", " ", task).strip()
    sentences = [s.strip() for s in re.split(r"[。.!?]+", cleaned) if s.strip()]
    objective = sentences[0] if sentences else cleaned

    explicit_constraints: List[str] = []
    if isinstance(constraints, dict):
        for key in ("required", "must", "priority"):
            value = constraints.get(key)
            if isinstance(value, list):
                explicit_constraints.extend(str(v) for v in value)
            elif isinstance(value, str):
                explicit_constraints.append(value)

    hidden_conditions: List[str] = []
    if "safety" in cleaned.lower() or "安全" in cleaned:
        hidden_conditions.append("safety_guard")
    if context:
        hidden_conditions.append("context_dependency")
    if len(cleaned) > 240:
        hidden_conditions.append("long_horizon_task")

    structure = {
        "task_type": _detect_task_type(cleaned),
        "objective": objective,
        "subject": context.get("subject", "unspecified"),
        "explicit_constraints": explicit_constraints,
        "hidden_conditions": hidden_conditions,
        "requires_prerequisites": bool(context.get("history") or context.get("dependencies")),
    }

    trace = [
        f"task_type={structure['task_type']}",
        f"objective={objective[:80]}",
        f"explicit_constraints={len(explicit_constraints)} hidden_conditions={len(hidden_conditions)}",
    ]
    return structure, trace

