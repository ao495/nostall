from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .parallel_decision_phase_controller_v061 import ParallelDecisionPhaseControllerV061


class ParallelDecisionEngineV05:
    """
    Parallel-Decision Engine v0.5
    - v0.3 quality-aware scoring
    - safe auto-lr (decay + clamp + negative-correlation boost)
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
        "lr_alpha": 0.03,
        "lr_beta": 0.03,
        "lr_gamma": 0.03,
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
        lr_min: float = 0.01,
        lr_max: float = 0.10,
        lr_lambda: float = 0.25,
        lr_decay: float = 0.80,
        neg_corr_boost: float = 1.5,
    ) -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.state_path = self.out_dir / "decision_weight_state_v01.json"
        self.history_path = self.out_dir / "parallel_decision_history_v01.jsonl"
        self.alpha_lr = float(alpha_lr)
        self.beta_lr = float(beta_lr)
        self.gamma_lr = float(gamma_lr)
        self.max_step = float(max_step)
        self.alpha_range = alpha_range
        self.beta_range = beta_range
        self.gamma_range = gamma_range
        self.lr_min = float(lr_min)
        self.lr_max = float(lr_max)
        self.lr_lambda = float(lr_lambda)
        self.lr_decay = float(lr_decay)
        self.neg_corr_boost = float(neg_corr_boost)

    def decide(
        self,
        snapshots: Dict[str, Dict[str, Any]],
        gantt_tasks: List[Dict[str, Any]],
        *,
        runtime_eval: Optional[Dict[str, Any]] = None,
        runtime_eval_path: Optional[str] = None,
        equilibrium_v06_path: Optional[str] = None,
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
        corr = self._load_7d_correlations()
        auto_lr = self._compute_auto_lr(state=state, corr=corr)
        eq_score = self._load_equilibrium_score(equilibrium_v06_path)
        phase_info = ParallelDecisionPhaseControllerV061(str(self.out_dir)).update(eq_score)
        auto_lr = self._apply_phase_multiplier(auto_lr, phase_info.get("lr_multiplier", 1.0))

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

        weights_after = self._update_weights(weights_before, qsum, auto_lr)
        self._save_state(state, weights_after, qsum, auto_lr)
        self._append_history(
            weights_before=weights_before,
            weights_after=weights_after,
            qsum=qsum,
            auto_lr=auto_lr,
        )

        decision = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.5",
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
            "auto_lr": auto_lr,
            "phase": phase_info,
            "meta": {
                "version": "v0.5",
                "updated_by": "runtime_eval+auto_lr+phase_v061",
                "weights": {
                    "base_alpha_lr": self.alpha_lr,
                    "base_beta_lr": self.beta_lr,
                    "base_gamma_lr": self.gamma_lr,
                    "max_step": self.max_step,
                },
            },
        }
        out_path = self.out_dir / "decision_plan_v05.json"
        out_path.write_text(json.dumps(decision, ensure_ascii=False, indent=2), encoding="utf-8")
        decision["output_path"] = str(out_path)
        decision["state_path"] = str(self.state_path)
        decision["history_path"] = str(self.history_path)
        decision["phase_state_path"] = str(phase_info.get("state_path", ""))
        return decision

    def _load_equilibrium_score(self, equilibrium_v06_path: Optional[str]) -> float:
        p = Path(equilibrium_v06_path) if equilibrium_v06_path else (self.out_dir / "decision_equilibrium_v06.json")
        if not p.exists():
            return 0.0
        try:
            payload = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return 0.0
        if not isinstance(payload, dict):
            return 0.0
        eq = payload.get("equilibrium", {})
        if not isinstance(eq, dict):
            return 0.0
        return self._to_float(eq.get("equilibrium_score", 0.0), 0.0)

    def _apply_phase_multiplier(self, auto_lr: Dict[str, Any], multiplier: Any) -> Dict[str, Any]:
        out = dict(auto_lr)
        used = dict(auto_lr.get("used_lr", {})) if isinstance(auto_lr.get("used_lr"), dict) else {}
        m = self._to_float(multiplier, 1.0)
        used = {
            "alpha": round(self._clamp(self._to_float(used.get("alpha", self.alpha_lr), self.alpha_lr) * m, self.lr_min, self.lr_max), 6),
            "beta": round(self._clamp(self._to_float(used.get("beta", self.beta_lr), self.beta_lr) * m, self.lr_min, self.lr_max), 6),
            "gamma": round(self._clamp(self._to_float(used.get("gamma", self.gamma_lr), self.gamma_lr) * m, self.lr_min, self.lr_max), 6),
        }
        out["used_lr"] = used
        out["phase_lr_multiplier"] = round(m, 6)
        return out

    def _compute_auto_lr(self, *, state: Dict[str, Any], corr: Dict[str, float]) -> Dict[str, Any]:
        base = {
            "alpha": self.alpha_lr,
            "beta": self.beta_lr,
            "gamma": self.gamma_lr,
        }
        prev = {
            "alpha": float(state.get("lr_alpha", self.alpha_lr)),
            "beta": float(state.get("lr_beta", self.beta_lr)),
            "gamma": float(state.get("lr_gamma", self.gamma_lr)),
        }
        corr_alpha = float(corr.get("corr_alpha_stability", 0.0))
        corr_beta = float(corr.get("corr_beta_drift", 0.0))
        corr_gamma = float(corr.get("corr_gamma_risk", 0.0))

        def _raw_lr(base_lr: float, c: float) -> float:
            dev = abs(c - 1.0)
            lr = base_lr * (1.0 + self.lr_lambda * dev)
            if c < 0.0:
                lr *= self.neg_corr_boost
            return lr

        raw = {
            "alpha": _raw_lr(base["alpha"], corr_alpha),
            "beta": _raw_lr(base["beta"], corr_beta),
            "gamma": _raw_lr(base["gamma"], corr_gamma),
        }
        # safety: dampen transition to avoid abrupt lr jumps
        damped = {
            k: (self.lr_decay * prev[k]) + ((1.0 - self.lr_decay) * raw[k]) for k in ("alpha", "beta", "gamma")
        }
        used = {k: self._clamp(damped[k], self.lr_min, self.lr_max) for k in ("alpha", "beta", "gamma")}
        return {
            "base_lr": base,
            "prev_lr": prev,
            "raw_lr": {k: round(v, 6) for k, v in raw.items()},
            "used_lr": {k: round(v, 6) for k, v in used.items()},
            "corr_alpha_stability": round(corr_alpha, 6),
            "corr_beta_drift": round(corr_beta, 6),
            "corr_gamma_risk": round(corr_gamma, 6),
            "lr_decay": self.lr_decay,
            "lr_lambda": self.lr_lambda,
            "neg_corr_boost": self.neg_corr_boost,
            "lr_min": self.lr_min,
            "lr_max": self.lr_max,
        }

    def _load_7d_correlations(self) -> Dict[str, float]:
        rows = self._read_jsonl(self.history_path)
        subset = rows[-7:]
        alpha: List[float] = []
        beta: List[float] = []
        gamma: List[float] = []
        s: List[float] = []
        d: List[float] = []
        r: List[float] = []
        for x in subset:
            wa = x.get("weights_after", {})
            sq = x.get("snapshot_quality_summary", {})
            if not isinstance(wa, dict):
                wa = {}
            if not isinstance(sq, dict):
                sq = {}
            alpha.append(float(wa.get("alpha", 0.0)))
            beta.append(float(wa.get("beta", 0.0)))
            gamma.append(float(wa.get("gamma", 0.0)))
            s.append(float(x.get("avg_stability", sq.get("avg_stability", 0.0))))
            d.append(float(x.get("avg_drift", sq.get("avg_drift", 0.0))))
            r.append(float(x.get("avg_risk", sq.get("avg_risk", 0.0))))
        return {
            "corr_alpha_stability": self._pearson(alpha, s),
            "corr_beta_drift": self._pearson(beta, d),
            "corr_gamma_risk": self._pearson(gamma, r),
        }

    def _update_weights(self, w: Dict[str, float], qsum: Dict[str, float], auto_lr: Dict[str, Any]) -> Dict[str, float]:
        used_lr = auto_lr.get("used_lr", {})
        lr_alpha = float(used_lr.get("alpha", self.alpha_lr))
        lr_beta = float(used_lr.get("beta", self.beta_lr))
        lr_gamma = float(used_lr.get("gamma", self.gamma_lr))
        d_alpha = self._clip_step(lr_alpha * (0.8 - qsum["avg_stability"]), self.max_step)
        d_beta = self._clip_step(lr_beta * (qsum["avg_drift"] - 0.2), self.max_step)
        d_gamma = self._clip_step(lr_gamma * (qsum["avg_risk"] - 0.3), self.max_step)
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

    def _save_state(
        self,
        state: Dict[str, Any],
        weights_after: Dict[str, float],
        qsum: Dict[str, float],
        auto_lr: Dict[str, Any],
    ) -> None:
        history = state.get("history", [])
        if not isinstance(history, list):
            history = []
        state["alpha"] = weights_after["alpha"]
        state["beta"] = weights_after["beta"]
        state["gamma"] = weights_after["gamma"]
        used_lr = auto_lr.get("used_lr", {})
        state["lr_alpha"] = float(used_lr.get("alpha", self.alpha_lr))
        state["lr_beta"] = float(used_lr.get("beta", self.beta_lr))
        state["lr_gamma"] = float(used_lr.get("gamma", self.gamma_lr))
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
                "lr_alpha": state["lr_alpha"],
                "lr_beta": state["lr_beta"],
                "lr_gamma": state["lr_gamma"],
            }
        )
        state["history"] = history[-200:]
        self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def _append_history(
        self,
        *,
        weights_before: Dict[str, float],
        weights_after: Dict[str, float],
        qsum: Dict[str, float],
        auto_lr: Dict[str, Any],
    ) -> None:
        used_lr = auto_lr.get("used_lr", {})
        if not isinstance(used_lr, dict):
            used_lr = {}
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
            "avg_stability": float(qsum.get("avg_stability", 0.0)),
            "avg_drift": float(qsum.get("avg_drift", 0.0)),
            "avg_risk": float(qsum.get("avg_risk", 0.0)),
            "used_lr_alpha": float(used_lr.get("alpha", self.alpha_lr)),
            "used_lr_beta": float(used_lr.get("beta", self.beta_lr)),
            "used_lr_gamma": float(used_lr.get("gamma", self.gamma_lr)),
            "phase_lr_multiplier": float(auto_lr.get("phase_lr_multiplier", 1.0)),
            "version": "v0.5",
        }
        with self.history_path.open("a", encoding="utf-8") as f:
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

    @staticmethod
    def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
        if not path.exists():
            return []
        rows: List[Dict[str, Any]] = []
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(obj, dict):
                    rows.append(obj)
        except OSError:
            return []
        return rows

    @staticmethod
    def _pearson(x: List[float], y: List[float]) -> float:
        n = min(len(x), len(y))
        if n < 2:
            return 0.0
        xs = [float(v) for v in x[:n]]
        ys = [float(v) for v in y[:n]]
        mx = sum(xs) / n
        my = sum(ys) / n
        vx = 0.0
        vy = 0.0
        cov = 0.0
        for i in range(n):
            dx = xs[i] - mx
            dy = ys[i] - my
            vx += dx * dx
            vy += dy * dy
            cov += dx * dy
        if vx <= 0.0 or vy <= 0.0:
            return 0.0
        return cov / ((vx ** 0.5) * (vy ** 0.5))

    @staticmethod
    def _to_float(v: Any, default: float = 0.0) -> float:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        if x != x or x in (float("inf"), float("-inf")):
            return default
        return x
