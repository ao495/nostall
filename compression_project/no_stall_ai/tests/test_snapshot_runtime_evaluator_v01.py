from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import SnapshotFactoryV01, SnapshotRuntimeEvaluatorV01


def test_snapshot_runtime_evaluator_v01_basic(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")

    evaluator = SnapshotRuntimeEvaluatorV01(str(tmp_path / "output"))
    result = evaluator.evaluate(snapshots)

    assert result["version"] == "v0.1"
    summary = result["summary"]
    assert summary["count"] == 3
    assert 0.0 <= float(summary["avg_stability"]) <= 1.0
    assert 0.0 <= float(summary["avg_drift"]) <= 1.0
    assert 0.0 <= float(summary["avg_risk"]) <= 1.0

    rows = result["snapshots"]
    assert len(rows) == 3
    types = {r["type"] for r in rows}
    assert types == {"design", "implement", "test"}
    for row in rows:
        assert 0.0 <= float(row["stability_score"]) <= 1.0
        assert 0.0 <= float(row["drift_score"]) <= 1.0
        assert 0.0 <= float(row["risk_score"]) <= 1.0

    out_path = Path(result["output_path"])
    assert out_path.exists()
    loaded = json.loads(out_path.read_text(encoding="utf-8"))
    assert loaded["summary"]["count"] == 3


def test_snapshot_runtime_evaluator_v01_detects_missing_sandbox(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")

    # Break one snapshot sandbox to verify penalty is applied.
    bad = snapshots["implement"]
    bad_meta = bad["metadata"]
    bad_sandbox = Path(str(bad_meta["sandbox_path"]))
    if bad_sandbox.exists():
        bad_sandbox.rmdir()

    evaluator = SnapshotRuntimeEvaluatorV01(str(tmp_path / "output"))
    result = evaluator.evaluate(snapshots)
    rows = {r["type"]: r for r in result["snapshots"]}

    assert rows["implement"]["drift_score"] > 0.0
    assert any("sandbox_path_missing" in x for x in rows["implement"]["issues"])
    assert rows["implement"]["stability_score"] < 1.0

