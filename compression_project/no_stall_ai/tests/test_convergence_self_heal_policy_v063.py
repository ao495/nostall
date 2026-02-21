from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_convergence_self_heal_policy_v063 import (
    build_self_heal_policy_v063,
)


def test_convergence_self_heal_policy_v063_build(tmp_path: Path) -> None:
    history = tmp_path / "heal_history.jsonl"
    insight = tmp_path / "insight.json"
    trend = tmp_path / "insight_trend.json"
    out = tmp_path / "policy.json"

    rows = [
        {
            "effectiveness": "success",
            "action": {"rerun": True, "reset": True, "depth_boost": 2},
            "before": {"drivers": ["variance_up", "steps_up"]},
        },
        {
            "effectiveness": "partial",
            "action": {"rerun": True, "reset": False, "depth_boost": 1},
            "before": {"drivers": ["variance_up"]},
        },
        {
            "effectiveness": "failure",
            "action": {"rerun": True, "reset": False, "depth_boost": 0},
            "before": {"drivers": ["contradiction_high"]},
        },
        {
            "effectiveness": "success",
            "action": {"rerun": True, "reset": True, "depth_boost": 3},
            "before": {"drivers": ["variance_up"]},
        },
    ]
    history.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    insight.write_text(
        json.dumps(
            {
                "version": "v2.1",
                "status": "watch",
                "flags": ["low_diversity", "dominance_risk"],
                "metrics": {
                    "diversity_ratio": 0.2,
                    "depth_heavy_ratio": 0.8,
                    "reset_heavy_ratio": 0.4,
                    "conservative_ratio": 0.3,
                    "dominance_gap": 0.35,
                    "selection_concentration": 0.72,
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    trend.write_text(
        json.dumps(
            {
                "version": "v2.1.2",
                "collapse_risk": 0.82,
                "trend_flags": ["risk_up", "stability_down", "divergence"],
                "trend_adjustments": {
                    "mode": "safe",
                    "depth_limit": 1,
                    "reset_boost": 0.8,
                    "branch_bias": "conservative",
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    build_self_heal_policy_v063(
        history_jsonl=history,
        output_json=out,
        civilization_insight_json=insight,
        civilization_insight_trend_json=trend,
        window_rows=120,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    rec = payload.get("recommended_policy", {})
    eff = payload.get("effectiveness_summary", {})
    assert payload.get("version") == "v0.7"
    assert float(rec.get("depth_boost_bias", 0.0)) > 0.0
    assert float(rec.get("rerun_priority", 0.0)) > 0.0
    assert "guard_max_depth_boost" in rec
    assert "over_treatment_risk" in payload
    assert isinstance(payload.get("driver_policy", {}), dict)
    assert float(eff.get("overall_success", 0.0)) > 0.0
    assert "civilization_insight" in payload
    assert "civilization_adjustments" in payload
    assert "civilization_trend" in payload
    adj = payload.get("civilization_adjustments", {})
    assert str(adj.get("mode", "")) == "safe"
    assert int(adj.get("depth_limit", 9)) == 1
    assert float(adj.get("reset_boost", 0.0)) >= 0.8
