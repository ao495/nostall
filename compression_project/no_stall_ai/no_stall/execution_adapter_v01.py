from __future__ import annotations

from typing import Any


def build_execution_dryrun_v01(
    *,
    execution_review: dict[str, Any],
    execution_candidate: dict[str, Any] | None,
) -> dict[str, Any]:
    review = execution_review.get("execution_review") or {}
    safe_to_execute = bool(review.get("safe_to_execute"))
    if not safe_to_execute:
        return {
            "version": "execution_adapter_v01",
            "dryrun_candidate": None,
            "adapter_reason": "no dryrun candidate because safe_to_execute is false",
        }
    if not execution_candidate:
        return {
            "version": "execution_adapter_v01",
            "dryrun_candidate": None,
            "adapter_reason": "no dryrun candidate because execution_candidate is missing",
        }
    return {
        "version": "execution_adapter_v01",
        "dryrun_candidate": {
            "type": execution_candidate.get("type"),
            "would_execute": False,
            "reason": "safe_to_execute=true, but adapter v01 is dryrun only",
        },
        "adapter_reason": "dryrun candidate emitted without execution",
    }
