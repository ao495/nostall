from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.parallel_decision import ParallelDecisionEquilibriumEngineV06


def test_parallel_decision_equilibrium_engine_v06_stable_phase(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    hist = out_dir / "parallel_decision_history_v01.jsonl"
    plan = out_dir / "decision_plan_v05.json"

    rows = []
    # Small lr oscillation and tiny weight update should converge to stable.
    for i in range(7):
        rows.append(
            {
                "timestamp": f"2026-02-{13 + i:02d}T00:00:00+00:00",
                "used_lr_alpha": 0.031 + (0.0002 * (i % 2)),
                "used_lr_beta": 0.041 + (0.0002 * (i % 2)),
                "used_lr_gamma": 0.051 + (0.0002 * (i % 2)),
            }
        )
    hist.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "weights_before": {"alpha": 1.00, "beta": 0.50, "gamma": 0.70},
                "weights_after": {"alpha": 1.002, "beta": 0.502, "gamma": 0.701},
            }
        ),
        encoding="utf-8",
    )

    engine = ParallelDecisionEquilibriumEngineV06(str(out_dir))
    result = engine.evaluate()
    assert result["version"] == "v0.6"
    assert Path(result["output_path"]).exists()
    eq = result["equilibrium"]
    assert 0.0 <= float(eq["equilibrium_score"]) <= 1.0
    assert eq["phase"] in {"stable", "converging", "exploring"}
    assert eq["phase"] == "stable"


def test_parallel_decision_equilibrium_engine_v06_exploring_phase(tmp_path: Path) -> None:
    out_dir = tmp_path / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    hist = out_dir / "parallel_decision_history_v01.jsonl"
    plan = out_dir / "decision_plan_v05.json"

    rows = []
    # Large oscillation + large weight deltas should produce exploring.
    vals_a = [0.01, 0.09, 0.02, 0.10, 0.03, 0.09, 0.02]
    vals_b = [0.02, 0.10, 0.01, 0.09, 0.03, 0.10, 0.01]
    vals_g = [0.03, 0.10, 0.02, 0.09, 0.01, 0.10, 0.02]
    for i in range(7):
        rows.append(
            {
                "timestamp": f"2026-02-{13 + i:02d}T00:00:00+00:00",
                "used_lr_alpha": vals_a[i],
                "used_lr_beta": vals_b[i],
                "used_lr_gamma": vals_g[i],
            }
        )
    hist.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in rows) + "\n", encoding="utf-8")
    plan.write_text(
        json.dumps(
            {
                "weights_before": {"alpha": 1.00, "beta": 0.50, "gamma": 0.70},
                "weights_after": {"alpha": 1.20, "beta": 0.80, "gamma": 1.00},
            }
        ),
        encoding="utf-8",
    )

    engine = ParallelDecisionEquilibriumEngineV06(str(out_dir))
    result = engine.evaluate()
    eq = result["equilibrium"]
    assert eq["phase"] == "exploring"

