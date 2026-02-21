from __future__ import annotations

from statistics import mean
from typing import Any, Callable, Dict, Iterable, List

from .parallel_view_sensor import ParallelViewSensor


class OutputConvergenceLoopV01:
    """Mini候補→Fusion→評価を収束条件まで回す最小ループ。"""

    def __init__(
        self,
        *,
        max_iter: int = 5,
        drift_threshold: float = 0.4,
        delta_drift_eps: float = 0.01,
        coherence_threshold: float = 0.8,
        sensor: ParallelViewSensor | None = None,
    ) -> None:
        self.max_iter = max(1, int(max_iter))
        self.drift_threshold = float(drift_threshold)
        self.delta_drift_eps = float(delta_drift_eps)
        self.coherence_threshold = float(coherence_threshold)
        self.sensor = sensor or ParallelViewSensor()

    def run(
        self,
        *,
        input_text: str,
        generate_candidates: Callable[[str, str, int, Dict[str, Any]], Iterable[str] | str],
        fuse_candidates: Callable[[List[str], str, int, Dict[str, Any]], str],
        context: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        ctx = dict(context or {})
        prev_output = str(ctx.get("initial_output", "") or "")
        prev_drift: float | None = None
        trace: List[Dict[str, Any]] = []

        for iteration in range(1, self.max_iter + 1):
            raw_candidates = generate_candidates(input_text, prev_output, iteration, ctx)
            candidates = self._normalize_candidates(raw_candidates)
            output = str(fuse_candidates(candidates, prev_output, iteration, ctx) or "")

            eva = self._evaluate(output, iteration, ctx)
            delta_drift = abs(eva["drift"] - prev_drift) if prev_drift is not None else None
            converged = self._is_converged(
                drift=eva["drift"],
                coherence=eva["coherence"],
                contradiction_count=eva["contradiction_count"],
                delta_drift=delta_drift,
            )

            trace.append(
                {
                    "iteration": iteration,
                    "output": output,
                    "drift": eva["drift"],
                    "coherence": eva["coherence"],
                    "contradiction_count": eva["contradiction_count"],
                    "delta_drift": delta_drift,
                    "converged": converged,
                }
            )

            if converged:
                return {
                    "final_output": output,
                    "converged": True,
                    "iterations": iteration,
                    "trace": trace,
                }

            prev_output = output
            prev_drift = eva["drift"]

        return {
            "final_output": prev_output,
            "converged": False,
            "iterations": self.max_iter,
            "trace": trace,
        }

    def _evaluate(self, output: str, iteration: int, context: Dict[str, Any]) -> Dict[str, float | int]:
        sensor_result = self.sensor.evaluate(context, output)
        scores = sensor_result.get("scores", {})
        failed = sensor_result.get("failed", [])
        if not isinstance(scores, dict):
            scores = {}
        if not isinstance(failed, list):
            failed = []

        coherence_eval = context.get("coherence_evaluator")
        if callable(coherence_eval):
            coherence = self._safe_float(coherence_eval(output, sensor_result, iteration, context), 0.0)
        else:
            coherence = self._safe_float(sensor_result.get("stability_score", -1.0), -1.0)
            if coherence < 0.0:
                vals = [self._safe_float(v, 0.0) for v in scores.values()]
                coherence = mean(vals) if vals else 0.0

        drift_eval = context.get("drift_evaluator")
        if callable(drift_eval):
            drift = self._safe_float(drift_eval(output, sensor_result, iteration, context), 1.0)
        else:
            structure_score = self._safe_float(scores.get("structure_drift", -1.0), -1.0)
            if structure_score >= 0.0:
                drift = max(0.0, min(1.0, 1.0 - structure_score))
            else:
                drift = max(0.0, min(1.0, 1.0 - coherence))

        contradiction_eval = context.get("contradiction_evaluator")
        if callable(contradiction_eval):
            contradiction_count = int(max(0, int(contradiction_eval(output, sensor_result, iteration, context))))
        else:
            contradiction_count = 1 if "consistency" in [str(x) for x in failed] else 0

        return {
            "drift": max(0.0, min(1.0, drift)),
            "coherence": max(0.0, min(1.0, coherence)),
            "contradiction_count": contradiction_count,
        }

    def _is_converged(
        self,
        *,
        drift: float,
        coherence: float,
        contradiction_count: int,
        delta_drift: float | None,
    ) -> bool:
        if contradiction_count > 0:
            return False
        if drift >= self.drift_threshold:
            return False
        if coherence < self.coherence_threshold:
            return False
        if delta_drift is None:
            return False
        return delta_drift < self.delta_drift_eps

    @staticmethod
    def _normalize_candidates(candidates: Iterable[str] | str) -> List[str]:
        if isinstance(candidates, str):
            return [candidates]
        out: List[str] = []
        for c in candidates:
            out.append(str(c))
        return out if out else [""]

    @staticmethod
    def _safe_float(v: Any, default: float) -> float:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        if x != x or x in (float("inf"), float("-inf")):
            return default
        return x

