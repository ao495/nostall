from __future__ import annotations

from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _safe_str_list(v: Any) -> List[str]:
    if not isinstance(v, list):
        return []
    return [str(x) for x in v if str(x).strip()]


def _build_action_payload(
    chain: Dict[str, Any],
    *,
    action_type: str,
    kind: str,
    research_phase: str,
    trigger: str,
    priority_base: float,
    priority_scale: float,
    min_priority: float,
    max_priority: float,
    cycles: int,
) -> Dict[str, Any]:
    chain_task_ids = _safe_str_list(chain.get("chain_task_ids"))
    root_task_id = str(chain.get("root_task_id", "")).strip()
    leaf_task_id = str(chain.get("leaf_task_id", "")).strip() or (chain_task_ids[-1] if chain_task_ids else "")
    law_id = str(chain.get("law_id", "")).strip()
    improvement = _safe_float(chain.get("total_metric_improvement", 0.0), 0.0)
    confidence = _safe_float(chain.get("final_confidence", 0.0), 0.0)
    chain_score = _safe_float(chain.get("chain_score", 0.0), 0.0)
    priority = max(min_priority, min(max_priority, priority_base + (priority_scale * chain_score)))

    return {
        "version": "v0.1",
        "action_type": action_type,
        "source": "top_chains_ui",
        "target_chain": {
            "root_task_id": root_task_id,
            "leaf_task_id": leaf_task_id,
            "chain_task_ids": chain_task_ids,
            "law_id": law_id or None,
            "metric": str(chain.get("metric", "score")),
            "improvement": improvement,
            "confidence": confidence,
            "chain_score": chain_score,
        },
        "enqueue_task": {
            "kind": kind,
            "research_phase": research_phase,
            "priority": round(priority, 6),
            "parent_task_id": leaf_task_id or None,
            "source": "top_chains_ui",
            "cycles": max(1, int(cycles)),
            "expected_gain": round(improvement, 6),
            "uncertainty": round(max(0.0, 1.0 - confidence), 6),
            "params": {
                "trigger": trigger,
                "root_task_id": root_task_id,
                "leaf_task_id": leaf_task_id,
                "chain_task_ids": chain_task_ids,
                "law_id": law_id or None,
            },
        },
    }


def build_validate_action_payload(chain: Dict[str, Any]) -> Dict[str, Any]:
    return _build_action_payload(
        chain,
        action_type="validate",
        kind="law_validation",
        research_phase="validation",
        trigger="top_chains_validate",
        priority_base=0.2,
        priority_scale=1.0,
        min_priority=0.1,
        max_priority=1.0,
        cycles=1,
    )


def build_deepen_action_payload(chain: Dict[str, Any]) -> Dict[str, Any]:
    chain_kinds = _safe_str_list(chain.get("task_kinds"))
    deepen_kind = chain_kinds[-1] if chain_kinds else "mutation_variance_test"
    return _build_action_payload(
        chain,
        action_type="deepen",
        kind=deepen_kind,
        research_phase="exploitation",
        trigger="top_chains_deepen",
        priority_base=0.25,
        priority_scale=0.8,
        min_priority=0.12,
        max_priority=0.95,
        cycles=2,
    )


def build_rerun_action_payload(chain: Dict[str, Any]) -> Dict[str, Any]:
    chain_kinds = _safe_str_list(chain.get("task_kinds"))
    rerun_kind = chain_kinds[-1] if chain_kinds else "law_validation"
    return _build_action_payload(
        chain,
        action_type="rerun",
        kind=rerun_kind,
        research_phase="validation" if rerun_kind == "law_validation" else "exploitation",
        trigger="top_chains_rerun",
        priority_base=0.18,
        priority_scale=0.7,
        min_priority=0.1,
        max_priority=0.9,
        cycles=1,
    )
