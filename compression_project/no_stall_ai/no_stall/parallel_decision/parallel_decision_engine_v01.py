from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class ParallelDecisionEngineV01:
    """
    Parallel-Decision Engine v0.1
    - Scores 4 proposals using impact/cost/stability/risk
    - Selects best proposal and emits decision_plan_v01.json
    """

    PROPOSALS = ("balanced", "speed_first", "safety_first", "cost_first")
    WEIGHTS: Dict[str, Dict[str, float]] = {
        "balanced": {"impact": 0.35, "cost": 0.20, "stability": 0.30, "risk": 0.15},
        "speed_first": {"impact": 0.30, "cost": 0.40, "stability": 0.20, "risk": 0.10},
        "safety_first": {"impact": 0.20, "cost": 0.10, "stability": 0.45, "risk": 0.25},
        "cost_first": {"impact": 0.20, "cost": 0.50, "stability": 0.20, "risk": 0.10},
    }

    def __init__(self, out_dir: str = "no_stall/parallel_decision/output") -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def decide(self, snapshots: Dict[str, Dict[str, Any]], gantt_tasks: List[Dict[str, Any]]) -> Dict[str, Any]:
        metrics = self._build_metrics(snapshots, gantt_tasks)

        scored: List[Dict[str, Any]] = []
        for name in self.PROPOSALS:
            w = self.WEIGHTS[name]
            score = (
                w["impact"] * metrics["impact"]
                + w["cost"] * metrics["cost"]
                + w["stability"] * metrics["stability"]
                + w["risk"] * metrics["risk"]
            )
            scored.append(
                {
                    "name": name,
                    "score": round(score, 6),
                    "weights": w,
                }
            )

        ranked = sorted(scored, key=lambda x: float(x["score"]), reverse=True)
        selected = ranked[0]
        decision = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.1",
            "metrics": metrics,
            "ranked_proposals": ranked,
            "selected_proposal": selected["name"],
            "selected_score": selected["score"],
        }

        out_path = self.out_dir / "decision_plan_v01.json"
        out_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
        decision["output_path"] = str(out_path)
        return decision

    @staticmethod
    def _build_metrics(snapshots: Dict[str, Dict[str, Any]], gantt_tasks: List[Dict[str, Any]]) -> Dict[str, float]:
        # impact: presence of all required snapshots
        present = {k for k in snapshots.keys()}
        impact = 1.0 if {"design", "implement", "test"}.issubset(present) else 0.6

        # cost: lower total duration => higher score in [0,1]
        total_duration = sum(int(t.get("duration_estimate", 1)) for t in gantt_tasks)
        cost = max(0.0, min(1.0, 1.0 - ((total_duration - 4) * 0.1)))

        # stability: all sandbox paths must be present
        stability = 1.0
        for stype in ("design", "implement", "test"):
            sandbox = ((snapshots.get(stype, {}) or {}).get("metadata", {}) or {}).get("sandbox_path")
            if not sandbox:
                stability = 0.6
                break

        # risk: inverse of instability; v0.1 static conservative baseline
        risk = 0.8 if stability >= 1.0 else 0.5

        return {
            "impact": round(float(impact), 6),
            "cost": round(float(cost), 6),
            "stability": round(float(stability), 6),
            "risk": round(float(risk), 6),
        }

