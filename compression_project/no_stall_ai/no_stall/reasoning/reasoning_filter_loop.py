from __future__ import annotations

import json
from statistics import mean
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict

from .output_convergence_loop_v01 import OutputConvergenceLoopV01
from .parallel_view_sensor import ParallelViewSensor
from .recovery_manager import recover_reasoning


class ReasoningFilterLoop:
    """
    推論フィルターループ。
    mode:
      - fast: 1回
      - stable: 2回
      - safe: 3回
      - zero_drift: 無限モード(内部安全上限は context["max_unbounded_loops"] 参照)
      - converge_v01: drift/coherence/contradiction 条件で出力収束
    """

    MODE_SETTINGS = {
        "fast": 1,
        "stable": 2,
        "safe": 3,
        "zero_drift": -1,
        "converge_v01": 2,
    }

    def __init__(self, mode: str = "stable", sensor: ParallelViewSensor | None = None) -> None:
        self.mode = str(mode or "stable")
        self.max_loops = self.MODE_SETTINGS.get(self.mode, 2)
        self.sensor = sensor or ParallelViewSensor()

    def run(
        self,
        context: Dict[str, Any],
        llm_fn: Callable[[str], str],
    ) -> Dict[str, Any]:
        if self.mode == "converge_v01":
            return self._run_convergence_loop(context, llm_fn)

        prompt = str(context.get("prompt", "") or "")
        initial_output = llm_fn(prompt)

        first_eval = self.sensor.evaluate(context, initial_output)
        thresholds = self._build_thresholds(context, first_eval.get("scores", {}))

        def sensor_evaluator(
            output_text: str,
            _previous_scores: Dict[str, float] | None = None,
            _loop: int = 0,
            _ctx: Dict[str, Any] | None = None,
        ) -> Dict[str, float]:
            ev = self.sensor.evaluate(context, output_text)
            scores = ev.get("scores", {})
            return scores if isinstance(scores, dict) else {}

        result = recover_reasoning(
            prompt=prompt,
            sensor_scores=first_eval.get("scores", {}),
            thresholds=thresholds,
            llm_callback=llm_fn,
            max_loops=self.max_loops,
            context={
                **context,
                "initial_output": initial_output,
                "sensor_evaluator": sensor_evaluator,
                "parallel_sensor_feedback": first_eval,
            },
        )

        sensor_trace = self._build_sensor_trace(result)
        loops_used = len(sensor_trace)
        return {
            "output": result.get("final_output", initial_output),
            "sensor_trace": sensor_trace,
            "loops_used": loops_used,
            "stabilized": bool(result.get("stabilized", False)),
            "recovery_result": result,
        }

    def _run_convergence_loop(
        self,
        context: Dict[str, Any],
        llm_fn: Callable[[str], str],
    ) -> Dict[str, Any]:
        prompt = str(context.get("prompt", "") or "")
        max_iter = int(context.get("convergence_max_iter", 5) or 5)
        loop = OutputConvergenceLoopV01(
            max_iter=max(1, max_iter),
            drift_threshold=self._safe_float(context.get("drift_threshold", 0.4), 0.4),
            delta_drift_eps=self._safe_float(context.get("delta_drift_eps", 0.01), 0.01),
            coherence_threshold=self._safe_float(context.get("coherence_threshold", 0.8), 0.8),
            sensor=self.sensor,
        )

        candidate_fn = context.get("convergence_generate_candidates")
        if not callable(candidate_fn):
            candidate_fn = lambda _inp, _prev, _it, _ctx: [llm_fn(prompt)]

        fuse_fn = context.get("convergence_fuse_candidates")
        if not callable(fuse_fn):
            fuse_fn = lambda candidates, _prev, _it, _ctx: (candidates[0] if candidates else "")

        result = loop.run(
            input_text=prompt,
            generate_candidates=candidate_fn,
            fuse_candidates=fuse_fn,
            context=context,
        )

        trace_rows = result.get("trace", [])
        sensor_trace = []
        if isinstance(trace_rows, list):
            for row in trace_rows:
                if not isinstance(row, dict):
                    continue
                contradiction_count = int(row.get("contradiction_count", 0))
                sensor_trace.append(
                    {
                        "loop": int(row.get("iteration", 0)),
                        "scores": {},
                        "failed": (["consistency"] if contradiction_count > 0 else []),
                        "stability_score": max(0.0, min(1.0, self._safe_float(row.get("coherence", 0.0), 0.0))),
                        "drift": max(0.0, min(1.0, self._safe_float(row.get("drift", 1.0), 1.0))),
                        "contradiction_count": contradiction_count,
                    }
                )

        self._write_convergence_trace(
            path_value=context.get("convergence_trace_output_path"),
            prompt=prompt,
            result=result,
        )

        return {
            "output": result.get("final_output", ""),
            "sensor_trace": sensor_trace,
            "loops_used": int(result.get("iterations", len(sensor_trace) or 0)),
            "stabilized": bool(result.get("converged", False)),
            "convergence_result": result,
        }

    def _write_convergence_trace(
        self,
        *,
        path_value: Any,
        prompt: str,
        result: Dict[str, Any],
    ) -> None:
        path = Path(str(path_value or "no_stall/reasoning/output/convergence_trace_v01.json"))
        payload = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mode": "converge_v01",
            "prompt_excerpt": (prompt[:160] + "...") if len(prompt) > 160 else prompt,
            "iterations": result.get("trace", []),
            "converged": bool(result.get("converged", False)),
            "iterations_count": int(result.get("iterations", 0) or 0),
            "final_output_excerpt": (
                (str(result.get("final_output", ""))[:400] + "...")
                if len(str(result.get("final_output", ""))) > 400
                else str(result.get("final_output", ""))
            ),
        }
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            # 保存失敗は推論結果に影響させない
            return

    def _build_thresholds(self, context: Dict[str, Any], scores: Dict[str, Any]) -> Dict[str, float]:
        explicit = context.get("sensor_thresholds")
        if isinstance(explicit, dict) and explicit:
            return {str(k): self._safe_float(v, self.sensor.threshold) for k, v in explicit.items()}
        return {str(k): self.sensor.threshold for k in scores.keys()}

    def _build_sensor_trace(self, recovery_result: Dict[str, Any]) -> list[Dict[str, Any]]:
        trace_out: list[Dict[str, Any]] = []
        drift_trace = recovery_result.get("drift_trace", [])
        if not isinstance(drift_trace, list):
            return trace_out
        for row in drift_trace:
            if not isinstance(row, dict):
                continue
            scores = row.get("sensor_scores", {})
            if not isinstance(scores, dict):
                scores = {}
            stability = self._safe_float(row.get("stability_score", -1.0), -1.0)
            if stability < 0.0:
                vals = [self._safe_float(v, 0.0) for v in scores.values()]
                stability = mean(vals) if vals else 0.0
            failed = row.get("failed", [])
            if not isinstance(failed, list):
                failed = []
            trace_out.append(
                {
                    "loop": int(row.get("loop", 0)),
                    "scores": {str(k): self._safe_float(v, 0.0) for k, v in scores.items()},
                    "failed": [str(x) for x in failed],
                    "stability_score": max(0.0, min(1.0, stability)),
                }
            )
        return trace_out

    @staticmethod
    def _safe_float(v: Any, default: float = 0.0) -> float:
        try:
            x = float(v)
        except (TypeError, ValueError):
            return default
        if x != x or x in (float("inf"), float("-inf")):
            return default
        return x

