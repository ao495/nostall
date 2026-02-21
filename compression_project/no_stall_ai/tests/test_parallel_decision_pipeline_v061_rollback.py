from __future__ import annotations

from pathlib import Path

import pytest

import no_stall_ai.no_stall.parallel_decision.run_parallel_decision_pipeline_v061 as mod


def test_parallel_decision_pipeline_v061_no_snapshot_on_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_dir = tmp_path / "out"
    snap_dir = tmp_path / "snap"
    snapshot_store = tmp_path / "snapshots"

    original_decide = mod.ParallelDecisionEngineV05.decide
    counter = {"n": 0}

    def _boom(self, *args, **kwargs):  # type: ignore[no-redef]
        counter["n"] += 1
        if counter["n"] >= 2:
            raise RuntimeError("intentional fail before commit")
        return original_decide(self, *args, **kwargs)

    monkeypatch.setattr(mod.ParallelDecisionEngineV05, "decide", _boom)

    with pytest.raises(RuntimeError):
        mod.run_parallel_decision_pipeline_v061(
            output_dir=str(out_dir),
            snapshot_base_dir=str(snap_dir),
            parent_state="main",
            snapshot_store_dir=str(snapshot_store),
            snapshot_tag="rollback",
        )

    # rollback: no promoted outputs and no snapshot directory created
    assert not (out_dir / "decision_plan_v05.json").exists()
    if snapshot_store.exists():
        assert not any(snapshot_store.iterdir())
