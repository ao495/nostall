from dataclasses import dataclass
from enum import Enum
from typing import List, Dict

import ast


class HazardType(str, Enum):
    API_REMOVED = "API_REMOVED"
    SIDE_EFFECT_INCREASED = "SIDE_EFFECT_INCREASED"
    CONTROL_FLOW_SHIFT = "CONTROL_FLOW_SHIFT"
    COMPLEXITY_INCREASE = "COMPLEXITY_INCREASE"


@dataclass
class Hazard:
    type: HazardType
    detail: str
    severity: float  # 0.0 - 1.0


def _collect_def_names(node: ast.AST) -> List[str]:
    return [n.name for n in ast.walk(node) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]


def _compare_defs(before: ast.AST, after: ast.AST) -> List[Hazard]:
    before_defs = set(_collect_def_names(before))
    after_defs = set(_collect_def_names(after))
    removed = before_defs - after_defs
    return [
        Hazard(
            type=HazardType.API_REMOVED,
            detail=f"{name} removed",
            severity=0.9,
        )
        for name in removed
    ]


def _measure_side_effects(node: ast.AST) -> int:
    return sum(1 for n in ast.walk(node) if isinstance(n, ast.Assign))


def _detect_side_effect_increase(before: ast.AST, after: ast.AST) -> List[Hazard]:
    before_side_effects = _measure_side_effects(before)
    after_side_effects = _measure_side_effects(after)
    if after_side_effects > before_side_effects:
        return [
            Hazard(
                type=HazardType.SIDE_EFFECT_INCREASED,
                detail=f"assign count {after_side_effects} > {before_side_effects}",
                severity=min(1.0, (after_side_effects - before_side_effects) / (before_side_effects + 1)),
            )
        ]
    return []


def _detect_control_flow_shift(before: ast.AST, after: ast.AST) -> List[Hazard]:
    before_loops = sum(1 for n in ast.walk(before) if isinstance(n, (ast.For, ast.While)))
    after_loops = sum(1 for n in ast.walk(after) if isinstance(n, (ast.For, ast.While)))
    if after_loops > before_loops:
        return [
            Hazard(
                type=HazardType.CONTROL_FLOW_SHIFT,
                detail=f"increased loop count {after_loops} vs {before_loops}",
                severity=min(1.0, (after_loops - before_loops) / (before_loops + 1)),
            )
        ]
    return []


def compute_safety_score(hazards: List[Hazard]) -> float:
    worst = max((h.severity for h in hazards), default=0.0)
    return max(0.0, 1.0 - worst * 0.8)


def run_diff_safety(original: str, patched: str) -> Dict:
    before = ast.parse(original)
    after = ast.parse(patched)
    hazards = []
    hazards.extend(_compare_defs(before, after))
    hazards.extend(_detect_side_effect_increase(before, after))
    hazards.extend(_detect_control_flow_shift(before, after))

    score = compute_safety_score(hazards)
    return {
        "safety_score": round(score, 3),
        "hazards": [
            {"type": h.type.value, "detail": h.detail, "severity": round(h.severity, 3)}
            for h in hazards
        ],
        "explanation": " | ".join(h.detail for h in hazards) if hazards else "Diff looks safe",
    }
