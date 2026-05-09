from __future__ import annotations

from typing import Any


def review_execution_candidate_v01(
    *,
    single_decision: str,
    execution_candidate: dict[str, Any] | None,
    weighted_trace: list[str] | None = None,
) -> dict[str, Any]:
    trace = list(weighted_trace or [])
    if single_decision != "allow":
        return {
            "version": "execution_review_v01",
            "execution_review": {
                "safe_to_execute": False,
                "review_reason": f"blocked because single_decision={single_decision}",
            },
        }
    if not execution_candidate:
        return {
            "version": "execution_review_v01",
            "execution_review": {
                "safe_to_execute": False,
                "review_reason": "blocked because execution_candidate is missing",
            },
        }
    if has_blocking_weighted_signal_v01(trace):
        return {
            "version": "execution_review_v01",
            "execution_review": {
                "safe_to_execute": False,
                "review_reason": "blocked because weighted_trace contains blocking signals",
            },
        }
    return {
        "version": "execution_review_v01",
        "execution_review": {
            "safe_to_execute": True,
            "review_reason": "allow decision with execution_candidate and no blocking weighted signals",
        },
    }


def has_blocking_weighted_signal_v01(weighted_trace: list[str]) -> bool:
    blocking_markers = [
        "strong hold signal",
        "medium escalate signal",
        "medium manual_review signal",
    ]
    return any(any(marker in line for marker in blocking_markers) for line in weighted_trace)
