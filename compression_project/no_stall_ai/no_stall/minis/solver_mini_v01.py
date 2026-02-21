from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class SolverMiniV01:
    base_confidence: float = 0.62

    def solve(self, problem: Dict[str, Any], context: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return solve_problem_v01(problem, context=context or {}, base_confidence=self.base_confidence)


def solve_problem_v01(
    problem: Dict[str, Any],
    *,
    context: Dict[str, Any] | None = None,
    base_confidence: float = 0.62,
) -> Dict[str, Any]:
    ctx = context or {}
    kind = str(problem.get("kind", "generic"))
    severity = str(problem.get("severity", "low"))
    confidence = float(base_confidence)
    if severity == "high":
        confidence -= 0.10
    elif severity == "low":
        confidence += 0.08

    if kind == "drift_control":
        actions = ["tighten_threshold", "prefer_stable_branch", "reduce_noise"]
        answer = "閾値を強化し、安定分岐を優先してドリフトを低減する。"
        confidence += 0.06
    elif kind == "contradiction_resolution":
        actions = ["align_rules", "deduplicate_claims", "apply_conflict_guard"]
        answer = "ルール整合と重複統合を行い、矛盾ガードで再発を抑える。"
        confidence += 0.03
    elif kind == "topic_resolution":
        topic = str((problem.get("signals") or {}).get("topic", "unknown"))
        actions = ["expand_context", "solve_subtasks", "record_dictionary_knowledge"]
        answer = f"トピック '{topic}' を分解し、サブタスク解決後に辞書へ永続化する。"
        confidence += 0.02
    else:
        actions = ["observe", "stabilize", "log_decision"]
        answer = "観測を継続し、安定化処理を優先してログへ残す。"

    if bool(ctx.get("safe_mode", False)):
        actions = actions + ["safe_guard"]
        confidence -= 0.04

    confidence = max(0.05, min(0.99, confidence))
    return {
        "problem_id": str(problem.get("id", "")),
        "kind": kind,
        "answer": answer,
        "actions": actions,
        "confidence": confidence,
    }

