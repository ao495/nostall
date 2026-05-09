from __future__ import annotations

from no_stall.execution_review_v01 import (
    has_blocking_weighted_signal_v01,
    review_execution_candidate_v01,
)


def test_execution_review_v01_allows_clean_allow_candidate() -> None:
    review = review_execution_candidate_v01(
        single_decision="allow",
        execution_candidate={
            "type": "resume_handoff_refresh",
            "reason": "high confidence and no stale signals",
        },
        weighted_trace=[
            "confidence=high (0.4) -> weak allow signal",
            "stale_handoff=false (0.0) -> no stale signal",
            "recovered_from_log=false (0.0) -> no recovery signal",
        ],
    )
    assert review == {
        "version": "execution_review_v01",
        "execution_review": {
            "safe_to_execute": True,
            "review_reason": (
                "allow decision with execution_candidate and no blocking weighted signals"
            ),
        },
    }


def test_execution_review_v01_blocks_non_allow_decision() -> None:
    review = review_execution_candidate_v01(
        single_decision="hold",
        execution_candidate=None,
        weighted_trace=[],
    )
    assert review["execution_review"]["safe_to_execute"] is False
    assert review["execution_review"]["review_reason"] == "blocked because single_decision=hold"


def test_execution_review_v01_blocks_missing_candidate() -> None:
    review = review_execution_candidate_v01(
        single_decision="allow",
        execution_candidate=None,
        weighted_trace=[],
    )
    assert review["execution_review"]["safe_to_execute"] is False
    assert review["execution_review"]["review_reason"] == (
        "blocked because execution_candidate is missing"
    )


def test_execution_review_v01_blocks_weighted_risk_signals() -> None:
    review = review_execution_candidate_v01(
        single_decision="allow",
        execution_candidate={"type": "resume_handoff_refresh"},
        weighted_trace=["stale_handoff=true (0.5) -> medium escalate signal"],
    )
    assert review["execution_review"]["safe_to_execute"] is False
    assert review["execution_review"]["review_reason"] == (
        "blocked because weighted_trace contains blocking signals"
    )


def test_has_blocking_weighted_signal_v01_detects_markers() -> None:
    assert has_blocking_weighted_signal_v01(["confidence=low (0.8) -> strong hold signal"])
    assert not has_blocking_weighted_signal_v01(
        ["confidence=high (0.4) -> weak allow signal"]
    )
