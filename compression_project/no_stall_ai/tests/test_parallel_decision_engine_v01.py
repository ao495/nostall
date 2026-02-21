from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import (
    GanttBuilderV01,
    ParallelDecisionEngineV01,
    SnapshotFactoryV01,
)


def test_parallel_decision_engine_v01_builds_ranked_plan(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")

    gantt_builder = GanttBuilderV01(str(tmp_path / "output"))
    gantt_path = Path(gantt_builder.build(snapshots))
    gantt_tasks = json.loads(gantt_path.read_text(encoding="utf-8"))

    engine = ParallelDecisionEngineV01(str(tmp_path / "output"))
    decision = engine.decide(snapshots, gantt_tasks)

    assert decision["version"] == "v0.1"
    assert "metrics" in decision
    metrics = decision["metrics"]
    for key in ("impact", "cost", "stability", "risk"):
        assert key in metrics
        assert 0.0 <= float(metrics[key]) <= 1.0

    ranked = decision.get("ranked_proposals", [])
    assert isinstance(ranked, list)
    assert len(ranked) == 4
    assert ranked[0]["score"] >= ranked[-1]["score"]
    assert decision.get("selected_proposal") in {x["name"] for x in ranked}

    out_path = Path(decision["output_path"])
    assert out_path.exists()
    loaded = json.loads(out_path.read_text(encoding="utf-8"))
    assert loaded["selected_proposal"] == decision["selected_proposal"]

