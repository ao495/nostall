from __future__ import annotations

from pathlib import Path
import json

from no_stall_ai.no_stall.parallel_decision.run_parallel_decision_pipeline_v061 import (
    run_parallel_decision_pipeline_v061,
)


def test_parallel_decision_pipeline_v061_outputs(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    snap_dir = tmp_path / "snap"
    snapshot_store = tmp_path / "snapshots"
    result = run_parallel_decision_pipeline_v061(
        output_dir=str(out_dir),
        snapshot_base_dir=str(snap_dir),
        parent_state="main",
        snapshot_store_dir=str(snapshot_store),
        snapshot_tag="test",
    )

    assert Path(result["decision_plan_v05_path"]).exists()
    assert Path(result["equilibrium_v06_path"]).exists()
    assert Path(result["phase_state_path"]).exists()
    assert Path(result["history_path"]).exists()
    assert result["phase"] in {"exploring", "converging", "stable"}
    assert isinstance(result["phase_score"], float)
    assert isinstance(result["phase_lr_multiplier"], float)
    snap_path = Path(result["snapshot_dir"])
    assert snap_path.exists()
    meta = json.loads((snap_path / "metadata.json").read_text(encoding="utf-8"))
    assert meta["source"] == "parallel_decision_v061"
    assert "decision_plan_v05.json" in meta["files"]
