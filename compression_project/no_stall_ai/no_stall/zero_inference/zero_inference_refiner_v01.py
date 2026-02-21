from __future__ import annotations

from typing import Any, Callable, Dict, List

from .zero_inference_v01 import build_zero_inference_v01


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _build_next_input(result: Dict[str, Any], fallback_input: Dict[str, Any] | str) -> Dict[str, Any] | str:
    input_payload = result.get("input", {}) if isinstance(result, dict) else {}
    if not isinstance(input_payload, dict):
        return fallback_input
    surface = str(input_payload.get("surface", "")).strip()
    if not surface:
        return fallback_input
    hints = input_payload.get("hints", [])
    if not isinstance(hints, list):
        hints = []
    next_hints = [str(x).strip().lower() for x in hints if str(x).strip()]
    if "zero_refine_pass" not in next_hints:
        next_hints.append("zero_refine_pass")
    return {"type": "structured", "raw": surface, "hints": next_hints}


def refine_zero_inference_v01(
    input_payload: Dict[str, Any] | str,
    max_loops: int = 3,
    drift_eps: float = 0.02,
    builder: Callable[[Dict[str, Any] | str], Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    run = builder or build_zero_inference_v01
    loops = max(1, int(max_loops))
    eps = max(0.0, float(drift_eps))

    history: List[Dict[str, Any]] = []
    current_input: Dict[str, Any] | str = input_payload
    last_drift: float | None = None
    final_result: Dict[str, Any] = {}

    for idx in range(loops):
        result = run(current_input)
        sensors = result.get("sensors", {}) if isinstance(result, dict) else {}
        if not isinstance(sensors, dict):
            sensors = {}
        drift = _safe_float(sensors.get("drift", 1.0), 1.0)
        coherence = _safe_float(sensors.get("coherence", 0.0), 0.0)
        stability = _safe_float(sensors.get("stability", 0.0), 0.0)
        best_mini = (
            result.get("fusion", {}).get("trace", {}).get("best_mini", "unknown")
            if isinstance(result.get("fusion"), dict)
            else "unknown"
        )

        history.append(
            {
                "iter": idx,
                "drift": round(drift, 6),
                "coherence": round(coherence, 6),
                "stability": round(stability, 6),
                "best_mini": str(best_mini),
            }
        )
        final_result = result

        if last_drift is not None and abs(last_drift - drift) < eps:
            break
        last_drift = drift
        current_input = _build_next_input(result, current_input)

    initial_drift = _safe_float(history[0].get("drift", 1.0), 1.0) if history else 1.0
    final_drift = _safe_float(history[-1].get("drift", 1.0), 1.0) if history else 1.0
    summary = {
        "iterations": len(history),
        "initial_drift": round(initial_drift, 6),
        "final_drift": round(final_drift, 6),
        "drift_delta": round(initial_drift - final_drift, 6),
        "converged": len(history) < loops or abs(initial_drift - final_drift) < eps,
    }

    return {
        "version": "v0.1",
        "final": final_result,
        "history": history,
        "summary": summary,
    }

