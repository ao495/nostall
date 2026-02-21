from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class ParallelDecisionEngineV02:
    """
    Parallel-Decision Engine v0.2
    - Uses v0.1 base metrics + runtime snapshot quality
    - Produces weighted score with learnable-style alpha/beta/gamma coefficients
    """

    PROPOSALS = ("balanced", "speed_first", "safety_first", "cost_first")
    BASE_WEIGHTS: Dict[str, Dict[str, float]] = {
        "balanced": {"impact": 0.35, "cost": 0.20, "stability": 0.30, "risk": 0.15},
        "speed_first": {"impact": 0.30, "cost": 0.40, "stability": 0.20, "risk": 0.10},
        "safety_first": {"impact": 0.20, "cost": 0.10, "stability": 0.45, "risk": 0.25},
        "cost_first": {"impact": 0.20, "cost": 0.50, "stability": 0.20, "risk": 0.10},
    }
    QUALITY_PROFILE: Dict[str, Dict[str, float]] = {
        "balanced": {"stability": 1.0, "drift": 1.0, "risk": 1.0},
        "speed_first": {"stability": 0.6, "drift": 0.6, "risk": 0.5},
        "safety_first": {"stability": 1.2, "drift": 1.1, "risk": 1.2},
        "cost_first": {"stability": 0.5, "drift": 0.8, "risk": 0.7},
    }

    def __init__(
        self,
        out_dir: str = "no_stall/parallel_decision/output",
        *,
        alpha: float = 1.0,
        beta: float = 0.5,
        gamma: float = 0.7,
    ) -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.alpha = float(alpha)
        self.beta = float(beta)
        self.gamma = float(gamma)

    def decide(
        self,
        snapshots: Dict[str, Dict[str, Any]],
        gantt_tasks: List[Dict[str, Any]],
        *,
        runtime_eval: Optional[Dict[str, Any]] = None,
        runtime_eval_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        metrics = self._build_base_metrics(snapshots, gantt_tasks)
        quality = self._extract_snapshot_quality(snapshots, runtime_eval, runtime_eval_path)

        scored: List[Dict[str, Any]] = []
        for name in self.PROPOSALS:
            base_w = self.BASE_WEIGHTS[name]
            base_score = (
                base_w["impact"] * metrics["impact"]
                + base_w["cost"] * metrics["cost"]
                + base_w["stability"] * metrics["stability"]
                + base_w["risk"] * metrics["risk"]
            )
            p = self.QUALITY_PROFILE[name]
            q_adj = (
                self.alpha * quality["summary"]["avg_stability"] * p["stability"]
                - self.beta * quality["summary"]["avg_drift"] * p["drift"]
                - self.gamma * quality["summary"]["avg_risk"] * p["risk"]
            )
            final_score = base_score + (0.25 * q_adj)
            scored.append(
                {
                    "name": name,
                    "base_score": round(base_score, 6),
                    "quality_adjustment": round(q_adj, 6),
                    "score": round(final_score, 6),
                    "base_weights": base_w,
                    "quality_profile": p,
                }
            )

        ranked = sorted(scored, key=lambda x: float(x["score"]), reverse=True)
        selected = ranked[0]
        decision = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.2",
            "metrics": metrics,
            "snapshot_quality": quality["snapshots"],
            "snapshot_quality_summary": quality["summary"],
            "ranked": ranked,
            "selected": {"id": selected["name"], "score": selected["score"]},
            # Compatibility fields
            "ranked_proposals": ranked,
            "selected_proposal": selected["name"],
            "selected_score": selected["score"],
            "meta": {
                "version": "v0.2",
                "weights": {"alpha": self.alpha, "beta": self.beta, "gamma": self.gamma},
            },
        }

        out_path = self.out_dir / "decision_plan_v02.json"
        out_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
        decision["output_path"] = str(out_path)
        return decision

    @staticmethod
    def _build_base_metrics(snapshots: Dict[str, Dict[str, Any]], gantt_tasks: List[Dict[str, Any]]) -> Dict[str, float]:
        present = {k for k in snapshots.keys()}
        impact = 1.0 if {"design", "implement", "test"}.issubset(present) else 0.6
        total_duration = sum(int(t.get("duration_estimate", 1)) for t in gantt_tasks)
        cost = max(0.0, min(1.0, 1.0 - ((total_duration - 4) * 0.1)))
        stability = 1.0
        for stype in ("design", "implement", "test"):
            sandbox = ((snapshots.get(stype, {}) or {}).get("metadata", {}) or {}).get("sandbox_path")
            if not sandbox:
                stability = 0.6
                break
        risk = 0.8 if stability >= 1.0 else 0.5
        return {
            "impact": round(float(impact), 6),
            "cost": round(float(cost), 6),
            "stability": round(float(stability), 6),
            "risk": round(float(risk), 6),
        }

    def _extract_snapshot_quality(
        self,
        snapshots: Dict[str, Dict[str, Any]],
        runtime_eval: Optional[Dict[str, Any]],
        runtime_eval_path: Optional[str],
    ) -> Dict[str, Any]:
        payload = runtime_eval if isinstance(runtime_eval, dict) else {}
        if not payload and runtime_eval_path:
            p = Path(runtime_eval_path)
            if p.exists():
                try:
                    payload = json.loads(p.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError):
                    payload = {}

        rows: Dict[str, Dict[str, float]] = {}
        for r in payload.get("snapshots", []) if isinstance(payload.get("snapshots"), list) else []:
            if not isinstance(r, dict):
                continue
            stype = str(r.get("type", "")).strip()
            if stype in {"design", "implement", "test"}:
                rows[stype] = {
                    "stability_score": float(r.get("stability_score", 1.0)),
                    "drift_score": float(r.get("drift_score", 0.0)),
                    "risk_score": float(r.get("risk_score", 0.25)),
                }

        # fallback when runtime eval is missing
        for stype in ("design", "implement", "test"):
            if stype not in rows:
                sandbox = ((snapshots.get(stype, {}) or {}).get("metadata", {}) or {}).get("sandbox_path")
                if sandbox:
                    rows[stype] = {"stability_score": 1.0, "drift_score": 0.0, "risk_score": 0.25}
                else:
                    rows[stype] = {"stability_score": 0.6, "drift_score": 0.4, "risk_score": 0.6}

        vals_s = [rows[s]["stability_score"] for s in ("design", "implement", "test")]
        vals_d = [rows[s]["drift_score"] for s in ("design", "implement", "test")]
        vals_r = [rows[s]["risk_score"] for s in ("design", "implement", "test")]
        summary = {
            "avg_stability": round(sum(vals_s) / 3.0, 6),
            "avg_drift": round(sum(vals_d) / 3.0, 6),
            "avg_risk": round(sum(vals_r) / 3.0, 6),
        }
        return {"snapshots": rows, "summary": summary}

