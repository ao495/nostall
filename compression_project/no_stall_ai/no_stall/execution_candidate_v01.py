from __future__ import annotations

from typing import Any


def build_execution_candidate_v01(gate_result: dict[str, Any]) -> dict[str, Any]:
    decision = str(gate_result.get("single_decision") or "hold")
    if decision != "allow":
        return {
            "version": "execution_candidate_v01",
            "single_decision": decision,
            "execution_candidate": None,
            "candidate_reason": f"no execution candidate because decision is {decision}",
        }
    return {
        "version": "execution_candidate_v01",
        "single_decision": decision,
        "execution_candidate": {
            "type": "resume_handoff_refresh",
            "reason": "high confidence and no stale signals",
        },
        "candidate_reason": "allow decision permits a read-only execution candidate suggestion",
    }
