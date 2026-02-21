from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import (
    GanttBuilderV01,
    ParallelDecisionEngineV05,
    SnapshotFactoryV01,
)


def test_parallel_decision_engine_v05_writes_auto_lr_and_outputs(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")
    gantt = json.loads(Path(GanttBuilderV01(str(tmp_path / "out")).build(snapshots)).read_text(encoding="utf-8"))

    # Seed 7d history with inverse alpha-stability relation to trigger negative-correlation boost.
    hist_path = tmp_path / "out" / "parallel_decision_history_v01.jsonl"
    rows = []
    for i in range(7):
        rows.append(
            {
                "timestamp": f"2026-02-{10 + i:02d}T00:00:00+00:00",
                "weights_after": {"alpha": 1.0 + (0.02 * i), "beta": 0.5 + (0.01 * i), "gamma": 0.7 + (0.01 * i)},
                "avg_stability": 0.9 - (0.02 * i),  # inverse
                "avg_drift": 0.2 + (0.01 * i),
                "avg_risk": 0.3 + (0.01 * i),
            }
        )
    hist_path.parent.mkdir(parents=True, exist_ok=True)
    hist_path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")

    runtime_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.62, "drift_score": 0.41, "risk_score": 0.48},
            {"type": "implement", "stability_score": 0.65, "drift_score": 0.40, "risk_score": 0.46},
            {"type": "test", "stability_score": 0.64, "drift_score": 0.39, "risk_score": 0.45},
        ]
    }
    engine = ParallelDecisionEngineV05(str(tmp_path / "out"))
    decision = engine.decide(snapshots, gantt, runtime_eval=runtime_eval)

    assert decision["version"] == "v0.5"
    assert Path(decision["output_path"]).exists()
    assert Path(decision["state_path"]).exists()
    assert Path(decision["history_path"]).exists()
    auto_lr = decision["auto_lr"]
    assert "used_lr" in auto_lr
    assert "corr_alpha_stability" in auto_lr
    assert float(auto_lr["used_lr"]["alpha"]) >= 0.01
    assert float(auto_lr["used_lr"]["alpha"]) <= 0.10
    assert float(auto_lr["used_lr"]["beta"]) >= 0.01
    assert float(auto_lr["used_lr"]["beta"]) <= 0.10
    assert float(auto_lr["used_lr"]["gamma"]) >= 0.01
    assert float(auto_lr["used_lr"]["gamma"]) <= 0.10
    hist_lines = [ln for ln in Path(decision["history_path"]).read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(hist_lines) >= 1
    last_hist = json.loads(hist_lines[-1])
    assert "used_lr_alpha" in last_hist
    assert "used_lr_beta" in last_hist
    assert "used_lr_gamma" in last_hist


def test_parallel_decision_engine_v05_lr_clamp_and_state_persist(tmp_path: Path) -> None:
    factory = SnapshotFactoryV01(str(tmp_path / "snapshots"))
    snapshots = factory.generate_all(parent_state="main")
    gantt = json.loads(Path(GanttBuilderV01(str(tmp_path / "out")).build(snapshots)).read_text(encoding="utf-8"))
    out_dir = Path(tmp_path / "out")
    out_dir.mkdir(parents=True, exist_ok=True)

    # Preload state with high previous lr values to verify clamping on persisted state.
    state_path = out_dir / "decision_weight_state_v01.json"
    state_path.write_text(
        json.dumps(
            {
                "alpha": 1.0,
                "beta": 0.5,
                "gamma": 0.7,
                "lr_alpha": 0.20,
                "lr_beta": 0.20,
                "lr_gamma": 0.20,
                "update_count": 0,
                "history": [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    runtime_eval = {
        "snapshots": [
            {"type": "design", "stability_score": 0.90, "drift_score": 0.10, "risk_score": 0.20},
            {"type": "implement", "stability_score": 0.92, "drift_score": 0.12, "risk_score": 0.22},
            {"type": "test", "stability_score": 0.91, "drift_score": 0.11, "risk_score": 0.21},
        ]
    }
    engine = ParallelDecisionEngineV05(str(out_dir))
    decision = engine.decide(snapshots, gantt, runtime_eval=runtime_eval)

    used_lr = decision["auto_lr"]["used_lr"]
    assert 0.01 <= float(used_lr["alpha"]) <= 0.10
    assert 0.01 <= float(used_lr["beta"]) <= 0.10
    assert 0.01 <= float(used_lr["gamma"]) <= 0.10

    state = json.loads(state_path.read_text(encoding="utf-8"))
    assert 0.01 <= float(state["lr_alpha"]) <= 0.10
    assert 0.01 <= float(state["lr_beta"]) <= 0.10
    assert 0.01 <= float(state["lr_gamma"]) <= 0.10
    assert int(state["update_count"]) == 1
