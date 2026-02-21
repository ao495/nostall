from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import (
    GanttBuilderV01,
    ParallelDecisionEngineV02,
    SnapshotFactoryV01,
)


def test_parallel_decision_engine_v02_outputs_expected_schema(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")
    gantt = json.loads(Path(GanttBuilderV01(str(tmp_path / "out")).build(snapshots)).read_text(encoding="utf-8"))

    runtime_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.95, "drift_score": 0.10, "risk_score": 0.30},
            {"type": "implement", "stability_score": 0.90, "drift_score": 0.15, "risk_score": 0.35},
            {"type": "test", "stability_score": 0.92, "drift_score": 0.12, "risk_score": 0.33},
        ]
    }
    decision = ParallelDecisionEngineV02(str(tmp_path / "out")).decide(
        snapshots, gantt, runtime_eval=runtime_eval
    )

    assert decision["version"] == "v0.2"
    assert "snapshot_quality" in decision
    assert "snapshot_quality_summary" in decision
    assert "ranked" in decision and len(decision["ranked"]) == 4
    assert "selected" in decision and "id" in decision["selected"]
    assert "meta" in decision and decision["meta"]["version"] == "v0.2"
    assert set(decision["snapshot_quality"].keys()) == {"design", "implement", "test"}

    out = Path(decision["output_path"])
    assert out.exists()
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["selected"]["id"] == decision["selected"]["id"]


def test_parallel_decision_engine_v02_runtime_quality_changes_ranking(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")
    gantt = json.loads(Path(GanttBuilderV01(str(tmp_path / "out")).build(snapshots)).read_text(encoding="utf-8"))

    engine = ParallelDecisionEngineV02(str(tmp_path / "out"))

    good_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.99, "drift_score": 0.02, "risk_score": 0.20},
            {"type": "implement", "stability_score": 0.98, "drift_score": 0.03, "risk_score": 0.22},
            {"type": "test", "stability_score": 0.99, "drift_score": 0.02, "risk_score": 0.20},
        ]
    }
    bad_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.40, "drift_score": 0.60, "risk_score": 0.80},
            {"type": "implement", "stability_score": 0.50, "drift_score": 0.50, "risk_score": 0.75},
            {"type": "test", "stability_score": 0.45, "drift_score": 0.55, "risk_score": 0.78},
        ]
    }

    d_good = engine.decide(snapshots, gantt, runtime_eval=good_eval)
    d_bad = engine.decide(snapshots, gantt, runtime_eval=bad_eval)

    selected_good = str(d_good["selected"]["id"])
    selected_bad = str(d_bad["selected"]["id"])
    # Runtime quality should be able to change decision outcome.
    assert selected_good != selected_bad

