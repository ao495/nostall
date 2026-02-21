from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .build_parallel_civilization_insight_v21 import build_parallel_civilization_insight_v21
from .run_parallel_convergence_v10 import _read_json, _to_float
from .run_parallel_convergence_v20 import run_parallel_convergence_v20


DEFAULT_PLAN_JSON = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_SELF_HEAL_POLICY_JSON = Path("no_stall/reasoning/output/convergence_self_heal_policy_v063.json")
DEFAULT_DRIFT_FORECAST_JSON = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_CIV_INSIGHT_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json")
DEFAULT_CIV_INSIGHT_TREND_JSON = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_trend_v211.json"
)
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_parallel_multi_compare_v22.json")


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def _profile_policy(base_policy: Dict[str, Any], profile: str) -> Dict[str, Any]:
    policy = dict(base_policy) if isinstance(base_policy, dict) else {}
    rec = policy.get("recommended_policy", {})
    if not isinstance(rec, dict):
        rec = {}
    civ_adj = policy.get("civilization_adjustments", {})
    if not isinstance(civ_adj, dict):
        civ_adj = {}

    if profile == "regulation_heavy":
        rec["reset_preference"] = _clamp01(max(_to_float(rec.get("reset_preference", 0.2), 0.2), 0.6))
        rec["depth_boost_bias"] = _clamp01(min(_to_float(rec.get("depth_boost_bias", 0.5), 0.5), 0.45))
        civ_adj["mode"] = "safe"
        civ_adj["depth_limit"] = 1
        civ_adj["branch_bias"] = "conservative"
    elif profile == "free_evolution":
        rec["reset_preference"] = _clamp01(min(_to_float(rec.get("reset_preference", 0.2), 0.2), 0.2))
        rec["depth_boost_bias"] = _clamp01(max(_to_float(rec.get("depth_boost_bias", 0.5), 0.5), 0.7))
        civ_adj["mode"] = "normal"
        civ_adj["depth_limit"] = 3
        civ_adj["branch_bias"] = "exploratory"
    else:
        # baseline
        civ_adj["mode"] = str(civ_adj.get("mode", "normal"))

    policy["recommended_policy"] = rec
    policy["civilization_adjustments"] = civ_adj
    return policy


def _score_profile(*, selected_score: float, insight_metrics: Dict[str, Any], insight_status: str) -> float:
    diversity = _to_float(insight_metrics.get("diversity_ratio", 0.0), 0.0)
    dominance_gap = _to_float(insight_metrics.get("dominance_gap", 1.0), 1.0)
    concentration = _to_float(insight_metrics.get("selection_concentration", 1.0), 1.0)
    newborn = _to_float(insight_metrics.get("newborn_ratio", 0.0), 0.0)

    status_penalty = 0.0
    if insight_status == "watch":
        status_penalty = 0.08
    elif insight_status == "critical":
        status_penalty = 0.20

    composite = (
        0.65 * _clamp01(selected_score)
        + 0.15 * _clamp01(diversity)
        + 0.10 * (1.0 - _clamp01(dominance_gap))
        + 0.05 * (1.0 - _clamp01(concentration))
        + 0.05 * _clamp01(newborn)
        - status_penalty
    )
    return _clamp01(composite)


def _extract_selected_contributions(compare_payload: Dict[str, Any]) -> Dict[str, float]:
    selected = compare_payload.get("selected", {}) if isinstance(compare_payload.get("selected"), dict) else {}
    score_breakdown = (
        selected.get("score_breakdown", {})
        if isinstance(selected.get("score_breakdown"), dict)
        else {}
    )
    return {
        "policy_net": _to_float(score_breakdown.get("policy_net", 0.0), 0.0),
        "evolution_net": _to_float(score_breakdown.get("evolution_net", 0.0), 0.0),
        "civilization_trend_net": _to_float(score_breakdown.get("civilization_trend_net", 0.0), 0.0),
        "driver_affinity_net": _to_float(score_breakdown.get("driver_affinity_net", 0.0), 0.0),
    }


def run_parallel_civilizations_v22(
    *,
    plan_json: Path,
    self_heal_policy_json: Path,
    drift_forecast_json: Path,
    civilization_insight_json: Path,
    civilization_insight_trend_json: Path,
    output_json: Path,
    branches: int = 10,
) -> Path:
    base_policy = _read_json(self_heal_policy_json)
    out_dir = output_json.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    profiles = [
        {"name": "baseline", "survivors": 4},
        {"name": "regulation_heavy", "survivors": 5},
        {"name": "free_evolution", "survivors": 3},
    ]
    runs: List[Dict[str, Any]] = []

    for p in profiles:
        name = str(p["name"])
        survivors = int(p["survivors"])
        suffix = f"v22_{name}"
        policy_path = out_dir / f"convergence_self_heal_policy_{suffix}.json"
        trace_path = out_dir / f"convergence_trace_{suffix}.json"
        hist_path = out_dir / f"convergence_trace_history_{suffix}.jsonl"
        compare_path = out_dir / f"convergence_parallel_compare_{suffix}.json"
        state_path = out_dir / f"convergence_parallel_civilization_state_{suffix}.json"
        insight_path = out_dir / f"convergence_parallel_civilization_insight_{suffix}.json"

        _write_json(policy_path, _profile_policy(base_policy, name))

        result = run_parallel_convergence_v20(
            plan_json=plan_json,
            output_json=trace_path,
            history_jsonl=hist_path,
            compare_json=compare_path,
            self_heal_policy_json=policy_path,
            drift_forecast_json=drift_forecast_json,
            civilization_state_json=state_path,
            civilization_insight_json=civilization_insight_json,
            civilization_insight_trend_json=civilization_insight_trend_json,
            branches=max(2, int(branches)),
            survivors=max(1, int(survivors)),
        )
        build_parallel_civilization_insight_v21(
            civilization_state_json=state_path,
            compare_json=compare_path,
            output_json=insight_path,
        )
        compare_payload = _read_json(compare_path)
        insight = _read_json(insight_path)
        metrics = insight.get("metrics", {}) if isinstance(insight.get("metrics"), dict) else {}
        status = str(insight.get("status", "healthy"))
        selected_score = _to_float(result.get("selected_score", 0.0), 0.0)
        composite = _score_profile(selected_score=selected_score, insight_metrics=metrics, insight_status=status)
        contributions = _extract_selected_contributions(compare_payload)
        selected_traits = (
            compare_payload.get("selected", {}).get("traits", {})
            if isinstance(compare_payload.get("selected"), dict)
            and isinstance(compare_payload.get("selected", {}).get("traits"), dict)
            else {}
        )

        runs.append(
            {
                "profile": name,
                "selected_branch_id": str(result.get("selected_branch_id", "")),
                "selected_score": selected_score,
                "composite_score": composite,
                "generation_after": int(_to_float(result.get("generation_after", 0), 0)),
                "insight_status": status,
                "insight_flags": insight.get("flags", []) if isinstance(insight.get("flags"), list) else [],
                "insight_metrics": metrics,
                "winner_contributions": contributions,
                "selected_traits": selected_traits,
                "artifacts": {
                    "trace_json": str(trace_path),
                    "compare_json": str(compare_path),
                    "state_json": str(state_path),
                    "insight_json": str(insight_path),
                    "policy_json": str(policy_path),
                },
            }
        )

    winner = max(runs, key=lambda x: _to_float(x.get("composite_score", 0.0), 0.0)) if runs else {}
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v2.2",
        "profiles": runs,
        "winner": {
            "profile": str(winner.get("profile", "")),
            "composite_score": _to_float(winner.get("composite_score", 0.0), 0.0),
            "selected_score": _to_float(winner.get("selected_score", 0.0), 0.0),
            "selected_branch_id": str(winner.get("selected_branch_id", "")),
            "insight_status": str(winner.get("insight_status", "")),
            "winner_contributions": (
                winner.get("winner_contributions", {})
                if isinstance(winner.get("winner_contributions"), dict)
                else {}
            ),
            "selected_traits": (
                winner.get("selected_traits", {})
                if isinstance(winner.get("selected_traits"), dict)
                else {}
            ),
        },
    }
    _write_json(output_json, payload)
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Run Multi-Civilization Comparative Engine (v2.2).")
    p.add_argument("--plan-json", default=str(DEFAULT_PLAN_JSON))
    p.add_argument("--self-heal-policy-json", default=str(DEFAULT_SELF_HEAL_POLICY_JSON))
    p.add_argument("--drift-forecast-json", default=str(DEFAULT_DRIFT_FORECAST_JSON))
    p.add_argument("--civilization-insight-json", default=str(DEFAULT_CIV_INSIGHT_JSON))
    p.add_argument("--civilization-insight-trend-json", default=str(DEFAULT_CIV_INSIGHT_TREND_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--branches", type=int, default=10)
    args = p.parse_args()

    out = run_parallel_civilizations_v22(
        plan_json=Path(args.plan_json),
        self_heal_policy_json=Path(args.self_heal_policy_json),
        drift_forecast_json=Path(args.drift_forecast_json),
        civilization_insight_json=Path(args.civilization_insight_json),
        civilization_insight_trend_json=Path(args.civilization_insight_trend_json),
        output_json=Path(args.output_json),
        branches=max(2, int(args.branches)),
    )
    payload = _read_json(out)
    winner = payload.get("winner", {}) if isinstance(payload.get("winner"), dict) else {}
    print(f"convergence_parallel_multi_compare_json={out}")
    print(f"parallel_multi_winner_profile={str(winner.get('profile', ''))}")
    print(f"parallel_multi_winner_score={_to_float(winner.get('composite_score', 0.0), 0.0):.6f}")


if __name__ == "__main__":
    main()
