from __future__ import annotations

from statistics import mean
from typing import Any, Dict, List, Tuple


class ParallelViewSensor:
    """
    多視点パラレル評価センサー。
    返却スキーマ:
    - scores: {view: 0.0-1.0}
    - failed: threshold 未達 view 一覧
    - stability_score: scores の平均
    - trace: view ごとの補助情報
    """

    DEFAULT_VIEWS = ["consistency", "logic", "role", "domain", "structure_drift"]

    def __init__(self, views: List[str] | None = None, threshold: float = 0.55) -> None:
        self.views = list(views or self.DEFAULT_VIEWS)
        self.threshold = float(threshold)

    def evaluate(self, context: Dict[str, Any], output: str) -> Dict[str, Any]:
        scores: Dict[str, float] = {}
        failed: List[str] = []
        trace: Dict[str, Dict[str, Any]] = {}

        for view in self.views:
            score, detail = self._evaluate_single_view(view, context, output)
            score_n = self._clamp01(score)
            scores[view] = score_n
            trace[view] = detail
            if score_n < self.threshold:
                failed.append(view)

        stability_score = mean(scores.values()) if scores else 0.0
        return {
            "scores": scores,
            "failed": failed,
            "stability_score": self._clamp01(stability_score),
            "trace": trace,
        }

    def _evaluate_single_view(
        self, view: str, context: Dict[str, Any], output: str
    ) -> Tuple[float, Dict[str, Any]]:
        text = str(output or "")

        if view == "consistency":
            score = 0.85 if "矛盾" not in text else 0.40
            return score, {"reason": "simple_consistency_check"}

        if view == "logic":
            score = 0.80 if "しかし" not in text else 0.60
            return score, {"reason": "logic_pattern_check"}

        if view == "role":
            expected = str(context.get("expected_role", "") or "")
            if not expected:
                return 0.70, {"expected_role": ""}
            score = 0.90 if expected in text else 0.50
            return score, {"expected_role": expected}

        if view == "domain":
            domain = str(context.get("domain", "") or "")
            if not domain:
                return 0.70, {"domain": ""}
            score = 0.75 if domain in text else 0.55
            return score, {"domain": domain}

        if view == "structure_drift":
            structural = context.get("structural_field", {}) or {}
            drift = self._safe_float(
                structural.get("drift", context.get("structural_drift", 0.0)),
                0.0,
            )
            score = max(0.0, 1.0 - drift)
            return score, {"struct_drift": drift}

        return 0.50, {"reason": "unknown_view"}

    @staticmethod
    def _safe_float(v: Any, default: float = 0.0) -> float:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        if x != x or x in (float("inf"), float("-inf")):
            return default
        return x

    @staticmethod
    def _clamp01(v: float) -> float:
        if v < 0.0:
            return 0.0
        if v > 1.0:
            return 1.0
        return float(v)

