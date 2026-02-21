from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class ParallelDecisionEquilibriumEngineV06:
    """
    v0.6 Equilibrium detector
    - input: parallel_decision_history_v01.jsonl (last 7), decision_plan_v05.json
    - output: decision_equilibrium_v06.json
    """

    def __init__(
        self,
        out_dir: str = "no_stall/parallel_decision/output",
        *,
        delta_lr_threshold: float = 0.01,
        var_lr_threshold: float = 0.005,
        delta_weight_threshold: float = 0.02,
    ) -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.history_path = self.out_dir / "parallel_decision_history_v01.jsonl"
        self.plan_path = self.out_dir / "decision_plan_v05.json"
        self.out_path = self.out_dir / "decision_equilibrium_v06.json"
        self.delta_lr_threshold = float(delta_lr_threshold)
        self.var_lr_threshold = float(var_lr_threshold)
        self.delta_weight_threshold = float(delta_weight_threshold)

    def evaluate(
        self,
        *,
        history_jsonl_path: str | None = None,
        decision_plan_v05_path: str | None = None,
    ) -> Dict[str, Any]:
        history_rows = self._read_jsonl(Path(history_jsonl_path) if history_jsonl_path else self.history_path)
        plan = self._read_json(Path(decision_plan_v05_path) if decision_plan_v05_path else self.plan_path)

        recent = history_rows[-7:]
        lr_alpha = [self._to_float(r.get("used_lr_alpha", 0.0), 0.0) for r in recent]
        lr_beta = [self._to_float(r.get("used_lr_beta", 0.0), 0.0) for r in recent]
        lr_gamma = [self._to_float(r.get("used_lr_gamma", 0.0), 0.0) for r in recent]

        wb = plan.get("weights_before", {}) if isinstance(plan.get("weights_before"), dict) else {}
        wa = plan.get("weights_after", {}) if isinstance(plan.get("weights_after"), dict) else {}

        alpha = self._build_axis(
            lr_values=lr_alpha,
            delta_weight=abs(self._to_float(wa.get("alpha", 0.0), 0.0) - self._to_float(wb.get("alpha", 0.0), 0.0)),
        )
        beta = self._build_axis(
            lr_values=lr_beta,
            delta_weight=abs(self._to_float(wa.get("beta", 0.0), 0.0) - self._to_float(wb.get("beta", 0.0), 0.0)),
        )
        gamma = self._build_axis(
            lr_values=lr_gamma,
            delta_weight=abs(self._to_float(wa.get("gamma", 0.0), 0.0) - self._to_float(wb.get("gamma", 0.0), 0.0)),
        )

        equilibrium_score = (alpha["score"] + beta["score"] + gamma["score"]) / 3.0
        if equilibrium_score > 0.75:
            phase = "stable"
        elif equilibrium_score > 0.45:
            phase = "converging"
        else:
            phase = "exploring"

        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.6",
            "equilibrium": {
                "alpha": alpha,
                "beta": beta,
                "gamma": gamma,
                "equilibrium_score": round(equilibrium_score, 6),
                "phase": phase,
            },
            "meta": {
                "window_days": 7,
                "thresholds": {
                    "delta_lr": self.delta_lr_threshold,
                    "var_lr": self.var_lr_threshold,
                    "delta_weight": self.delta_weight_threshold,
                },
            },
        }
        self.out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        payload["output_path"] = str(self.out_path)
        return payload

    def _build_axis(self, *, lr_values: List[float], delta_weight: float) -> Dict[str, float]:
        if len(lr_values) < 2:
            delta_lr = self.delta_lr_threshold
            var_lr = self.var_lr_threshold
        else:
            delta_lr = self._mean_abs_diff(lr_values)
            var_lr = self._variance(lr_values)

        score = (
            (1.0 - self._norm(delta_lr, self.delta_lr_threshold))
            * (1.0 - self._norm(var_lr, self.var_lr_threshold))
            * (1.0 - self._norm(delta_weight, self.delta_weight_threshold))
        )
        score = max(0.0, min(1.0, score))

        return {
            "delta_lr": round(delta_lr, 6),
            "var_lr": round(var_lr, 6),
            "delta_weight": round(delta_weight, 6),
            "score": round(score, 6),
        }

    @staticmethod
    def _to_float(v: Any, default: float = 0.0) -> float:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        if x != x or x in (float("inf"), float("-inf")):
            return default
        return x

    @staticmethod
    def _read_json(path: Path) -> Dict[str, Any]:
        if not path.exists():
            return {}
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return obj if isinstance(obj, dict) else {}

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
    def _mean_abs_diff(vals: List[float]) -> float:
        if len(vals) < 2:
            return 0.0
        diffs = [abs(vals[i] - vals[i - 1]) for i in range(1, len(vals))]
        return sum(diffs) / float(len(diffs))

    @staticmethod
    def _variance(vals: List[float]) -> float:
        if len(vals) < 2:
            return 0.0
        m = sum(vals) / float(len(vals))
        return sum((v - m) ** 2 for v in vals) / float(len(vals))

    @staticmethod
    def _norm(x: float, threshold: float) -> float:
        if threshold <= 0:
            return 1.0
        return max(0.0, min(1.0, float(x) / float(threshold)))

