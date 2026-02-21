from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.run_parallel_civilizations_v22 import run_parallel_civilizations_v22


def test_run_parallel_civilizations_v22_builds_compare_and_winner(tmp_path: Path) -> None:
    plan = tmp_path / "scheduler_plan.json"
    policy = tmp_path / "convergence_self_heal_policy_v063.json"
    drift = tmp_path / "convergence_drift_forecast_v04.json"
    civ_insight = tmp_path / "convergence_parallel_civilization_insight_v21.json"
    civ_trend = tmp_path / "convergence_parallel_civilization_insight_trend_v211.json"
    out = tmp_path / "convergence_parallel_multi_compare_v22.json"

    plan.write_text(json.dumps({"summary": "v2.2 multi civ run"}, ensure_ascii=False), encoding="utf-8")
    policy.write_text(
        json.dumps(
            {
                "version": "v0.7",
                "recommended_policy": {
                    "depth_boost_bias": 0.55,
                    "reset_preference": 0.25,
                    "rerun_priority": 0.70,
                },
                "civilization_adjustments": {
                    "mode": "normal",
                    "depth_limit": 2,
                    "branch_bias": "balanced",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    drift.write_text(json.dumps({"level": "Low", "likelihood": 0.31}, ensure_ascii=False), encoding="utf-8")
    civ_insight.write_text(
        json.dumps(
            {
                "version": "v2.1",
                "status": "healthy",
                "flags": [],
                "metrics": {"diversity_ratio": 0.55, "dominance_gap": 0.20, "selection_concentration": 0.45},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    civ_trend.write_text(
        json.dumps(
            {
                "version": "v2.1.2",
                "collapse_risk": 0.22,
                "trend_flags": ["stabilizing"],
                "trend_adjustments": {
                    "mode": "normal",
                    "depth_limit": 2,
                    "reset_boost": 0.10,
                    "branch_bias": "balanced",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result_path = run_parallel_civilizations_v22(
        plan_json=plan,
        self_heal_policy_json=policy,
        drift_forecast_json=drift,
        civilization_insight_json=civ_insight,
        civilization_insight_trend_json=civ_trend,
        output_json=out,
        branches=4,
    )

    assert result_path == out
    assert out.exists()
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("version") == "v2.2"
    profiles = payload.get("profiles", [])
    assert isinstance(profiles, list)
    assert len(profiles) == 3
    names = {str(p.get("profile", "")) for p in profiles if isinstance(p, dict)}
    assert names == {"baseline", "regulation_heavy", "free_evolution"}
    winner = payload.get("winner", {})
    assert isinstance(winner, dict)
    assert str(winner.get("profile", "")) in names
    assert 0.0 <= float(winner.get("composite_score", 0.0)) <= 1.0
    contrib = winner.get("winner_contributions", {})
    assert isinstance(contrib, dict)
    for k in ("policy_net", "evolution_net", "civilization_trend_net", "driver_affinity_net"):
        assert k in contrib
    assert isinstance(winner.get("selected_traits", {}), dict)
