from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


class ParallelDecisionEngineV03:
    """
    Parallel-Decision Engine v0.3
    - v0.2 quality-aware scoring
    - adaptive weight loop for alpha/beta/gamma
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

    DEFAULT_STATE = {
        "alpha": 1.0,
        "beta": 0.5,
        "gamma": 0.7,
        "update_count": 0,
        "history": [],
    }

    def __init__(
        self,
        out_dir: str = "no_stall/parallel_decision/output",
        *,
        alpha_lr: float = 0.03,
        beta_lr: float = 0.03,
        gamma_lr: float = 0.03,
        max_step: float = 0.05,
        alpha_range: tuple[float, float] = (0.7, 1.5),
        beta_range: tuple[float, float] = (0.2, 1.2),
        gamma_range: tuple[float, float] = (0.3, 1.5),
    ) -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.out_dir / "decision_weight_state_v01.json"
        self.alpha_lr = float(alpha_lr)
        self.beta_lr = float(beta_lr)
        self.gamma_lr = float(gamma_lr)
        self.max_step = float(max_step)
        self.alpha_range = alpha_range
        self.beta_range = beta_range
        self.gamma_range = gamma_range

    def decide(
        self,
        snapshots: Dict[str, Dict[str, Any]],
        gantt_tasks: List[Dict[str, Any]],
        *,
        runtime_eval: Optional[Dict[str, Any]] = None,
        runtime_eval_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        state = self._load_state()
        weights_before = {
            "alpha": float(state.get("alpha", 1.0)),
            "beta": float(state.get("beta", 0.5)),
            "gamma": float(state.get("gamma", 0.7)),
        }

        metrics = self._build_base_metrics(snapshots, gantt_tasks)
        quality = self._extract_snapshot_quality(snapshots, runtime_eval, runtime_eval_path)
        qsum = quality["summary"]

        scored: List[Dict[str, Any]] = []
        for name in self.PROPOSALS:
            bw = self.BASE_WEIGHTS[name]
            base_score = (
                bw["impact"] * metrics["impact"]
                + bw["cost"] * metrics["cost"]
                + bw["stability"] * metrics["stability"]
                + bw["risk"] * metrics["risk"]
            )
            p = self.QUALITY_PROFILE[name]
            q_adj = (
                weights_before["alpha"] * qsum["avg_stability"] * p["stability"]
                - weights_before["beta"] * qsum["avg_drift"] * p["drift"]
                - weights_before["gamma"] * qsum["avg_risk"] * p["risk"]
            )
            final_score = base_score + (0.25 * q_adj)
            scored.append(
                {
                    "name": name,
                    "base_score": round(base_score, 6),
                    "quality_adjustment": round(q_adj, 6),
                    "score": round(final_score, 6),
                    "base_weights": bw,
                    "quality_profile": p,
                }
            )

        ranked = sorted(scored, key=lambda x: float(x["score"]), reverse=True)
        selected = ranked[0]

        weights_after = self._update_weights(weights_before, qsum)
        self._save_state(state, weights_after, qsum)

        decision = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.3",
            "metrics": metrics,
            "snapshot_quality": quality["snapshots"],
            "snapshot_quality_summary": qsum,
            "weights_before": weights_before,
            "weights_after": weights_after,
            "ranked": ranked,
            "selected": {"id": selected["name"], "score": selected["score"]},
            # compatibility
            "ranked_proposals": ranked,
            "selected_proposal": selected["name"],
            "selected_score": selected["score"],
            "meta": {
                "version": "v0.3",
                "updated_by": "runtime_eval",
                "weights": {
                    "alpha_lr": self.alpha_lr,
                    "beta_lr": self.beta_lr,
                    "gamma_lr": self.gamma_lr,
                    "max_step": self.max_step,
                },
            },
        }
        out_path = self.out_dir / "decision_plan_v03.json"
        out_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
        self._append_history(weights_before=weights_before, weights_after=weights_after, qsum=qsum)
        decision["output_path"] = str(out_path)
        decision["state_path"] = str(self.state_path)
        decision["history_path"] = str(self.out_dir / "parallel_decision_history_v01.jsonl")
        return decision

    def _update_weights(self, w: Dict[str, float], qsum: Dict[str, float]) -> Dict[str, float]:
        # Balanced update: move slowly around stable operating points.
        d_alpha = self._clip_step(self.alpha_lr * (0.8 - qsum["avg_stability"]))
        d_beta = self._clip_step(self.beta_lr * (qsum["avg_drift"] - 0.2))
        d_gamma = self._clip_step(self.gamma_lr * (qsum["avg_risk"] - 0.3))
        alpha = self._clamp(w["alpha"] + d_alpha, *self.alpha_range)
        beta = self._clamp(w["beta"] + d_beta, *self.beta_range)
        gamma = self._clamp(w["gamma"] + d_gamma, *self.gamma_range)
        return {"alpha": round(alpha, 6), "beta": round(beta, 6), "gamma": round(gamma, 6)}

    def _load_state(self) -> Dict[str, Any]:
        if not self.state_path.exists():
            return dict(self.DEFAULT_STATE)
        try:
            payload = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return dict(self.DEFAULT_STATE)
        if not isinstance(payload, dict):
            return dict(self.DEFAULT_STATE)
        out = dict(self.DEFAULT_STATE)
        out.update(payload)
        if not isinstance(out.get("history"), list):
            out["history"] = []
        return out

    def _save_state(self, state: Dict[str, Any], weights_after: Dict[str, float], qsum: Dict[str, float]) -> None:
        history = state.get("history", [])
        if not isinstance(history, list):
            history = []
        state["alpha"] = weights_after["alpha"]
        state["beta"] = weights_after["beta"]
        state["gamma"] = weights_after["gamma"]
        state["update_count"] = int(state.get("update_count", 0)) + 1
        history.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "alpha": weights_after["alpha"],
                "beta": weights_after["beta"],
                "gamma": weights_after["gamma"],
                "avg_stability": qsum["avg_stability"],
                "avg_drift": qsum["avg_drift"],
                "avg_risk": qsum["avg_risk"],
            }
        )
        # keep state small
        state["history"] = history[-200:]
        self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def _append_history(
        self,
        *,
        weights_before: Dict[str, float],
        weights_after: Dict[str, float],
        qsum: Dict[str, float],
    ) -> None:
        history_path = self.out_dir / "parallel_decision_history_v01.jsonl"
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "weights_before": {
                "alpha": float(weights_before.get("alpha", 0.0)),
                "beta": float(weights_before.get("beta", 0.0)),
                "gamma": float(weights_before.get("gamma", 0.0)),
            },
            "weights_after": {
                "alpha": float(weights_after.get("alpha", 0.0)),
                "beta": float(weights_after.get("beta", 0.0)),
                "gamma": float(weights_after.get("gamma", 0.0)),
            },
            "delta": {
                "alpha": float(weights_after.get("alpha", 0.0)) - float(weights_before.get("alpha", 0.0)),
                "beta": float(weights_after.get("beta", 0.0)) - float(weights_before.get("beta", 0.0)),
                "gamma": float(weights_after.get("gamma", 0.0)) - float(weights_before.get("gamma", 0.0)),
            },
            "snapshot_quality_summary": {
                "avg_stability": float(qsum.get("avg_stability", 0.0)),
                "avg_drift": float(qsum.get("avg_drift", 0.0)),
                "avg_risk": float(qsum.get("avg_risk", 0.0)),
            },
            # v0.4 dashboard overlay reads these directly for lightweight plotting.
            "avg_stability": float(qsum.get("avg_stability", 0.0)),
            "avg_drift": float(qsum.get("avg_drift", 0.0)),
            "avg_risk": float(qsum.get("avg_risk", 0.0)),
            "version": "v0.3",
        }
        with history_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    @staticmethod
    def _clip_step(v: float, max_step: float = 0.05) -> float:
        return max(-max_step, min(max_step, float(v)))

    @staticmethod
    def _clamp(v: float, lo: float, hi: float) -> float:
        return max(lo, min(hi, float(v)))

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
        source_rows = payload.get("snapshots", []) if isinstance(payload.get("snapshots"), list) else []
        for r in source_rows:
            if not isinstance(r, dict):
                continue
            stype = str(r.get("type", "")).strip()
            if stype in {"design", "implement", "test"}:
                rows[stype] = {
                    "stability_score": float(r.get("stability_score", 1.0)),
                    "drift_score": float(r.get("drift_score", 0.0)),
                    "risk_score": float(r.get("risk_score", 0.25)),
                }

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
