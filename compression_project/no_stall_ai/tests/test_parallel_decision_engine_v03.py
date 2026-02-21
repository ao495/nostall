from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import (
    GanttBuilderV01,
    ParallelDecisionEngineV03,
    SnapshotFactoryV01,
)


def test_parallel_decision_engine_v03_updates_weights_and_writes_state(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")
    gantt = json.loads(Path(GanttBuilderV01(str(tmp_path / "out")).build(snapshots)).read_text(encoding="utf-8"))

    runtime_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.50, "drift_score": 0.60, "risk_score": 0.80},
            {"type": "implement", "stability_score": 0.55, "drift_score": 0.55, "risk_score": 0.75},
            {"type": "test", "stability_score": 0.52, "drift_score": 0.58, "risk_score": 0.78},
        ]
    }
    engine = ParallelDecisionEngineV03(str(tmp_path / "out"))
    decision = engine.decide(snapshots, gantt, runtime_eval=runtime_eval)

    assert decision["version"] == "v0.3"
    assert "weights_before" in decision and "weights_after" in decision
    before = decision["weights_before"]
    after = decision["weights_after"]
    assert before != after
    assert "meta" in decision and decision["meta"]["version"] == "v0.3"

    state_path = Path(decision["state_path"])
    assert state_path.exists()
    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert int(state["update_count"]) == 1
    assert isinstance(state["history"], list) and len(state["history"]) == 1
    history_path = Path(decision["history_path"])
    assert history_path.exists()
    history_lines = [ln for ln in history_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(history_lines) == 1
    latest = json.loads(history_lines[-1])
    assert "weights_before" in latest
    assert "weights_after" in latest
    assert "delta" in latest
    assert "avg_stability" in latest
    assert "avg_drift" in latest
    assert "avg_risk" in latest


def test_parallel_decision_engine_v03_clamps_weights(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")
    gantt = json.loads(Path(GanttBuilderV01(str(tmp_path / "out")).build(snapshots)).read_text(encoding="utf-8"))
    out_dir = Path(tmp_path / "out")
    out_dir.mkdir(parents=True, exist_ok=True)

    # preload near upper bounds
    state_path = out_dir / "decision_weight_state_v01.json"
    state_path.write_text(
        json.dumps(
            {
                "alpha": 1.49,
                "beta": 1.19,
                "gamma": 1.49,
                "update_count": 0,
                "history": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    runtime_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.10, "drift_score": 0.95, "risk_score": 0.98},
            {"type": "implement", "stability_score": 0.10, "drift_score": 0.95, "risk_score": 0.98},
            {"type": "test", "stability_score": 0.10, "drift_score": 0.95, "risk_score": 0.98},
        ]
    }

    engine = ParallelDecisionEngineV03(str(out_dir))
    decision = engine.decide(snapshots, gantt, runtime_eval=runtime_eval)
    after = decision["weights_after"]
    assert 0.7 <= float(after["alpha"]) <= 1.5
    assert 0.2 <= float(after["beta"]) <= 1.2
    assert 0.3 <= float(after["gamma"]) <= 1.5
