from __future__ import annotations

from no_stall.execution_adapter_v01 import build_execution_dryrun_v01


def test_execution_adapter_v01_emits_dryrun_candidate_when_safe() -> None:
    result = build_execution_dryrun_v01(
        execution_review={"execution_review": {"safe_to_execute": True}},
        execution_candidate={
            "type": "resume_handoff_refresh",
            "reason": "high confidence and no stale signals",
        },
    )
    assert result == {
        "version": "execution_adapter_v01",
        "dryrun_candidate": {
            "type": "resume_handoff_refresh",
            "would_execute": False,
            "reason": "safe_to_execute=true, but adapter v01 is dryrun only",
        },
        "adapter_reason": "dryrun candidate emitted without execution",
    }


def test_execution_adapter_v01_blocks_when_not_safe() -> None:
    result = build_execution_dryrun_v01(
        execution_review={"execution_review": {"safe_to_execute": False}},
        execution_candidate={"type": "resume_handoff_refresh"},
    )
    assert result["dryrun_candidate"] is None
    assert result["adapter_reason"] == "no dryrun candidate because safe_to_execute is false"


def test_execution_adapter_v01_blocks_missing_candidate() -> None:
    result = build_execution_dryrun_v01(
        execution_review={"execution_review": {"safe_to_execute": True}},
        execution_candidate=None,
    )
    assert result["dryrun_candidate"] is None
    assert result["adapter_reason"] == (
        "no dryrun candidate because execution_candidate is missing"
    )


def test_execution_adapter_v01_never_executes_or_mutates() -> None:
    result = build_execution_dryrun_v01(
        execution_review={"execution_review": {"safe_to_execute": True}},
        execution_candidate={"type": "resume_handoff_refresh"},
    )
    assert result["dryrun_candidate"]["would_execute"] is False
    assert "execution_result" not in result
    assert "mutation" not in result
