from __future__ import annotations

from typing import Any

from no_stall.gate_pipeline_v02 import run_gate_pipeline_v02


SIGNAL_WEIGHTS_V03 = {
    "confidence_low": 0.8,
    "confidence_high": 0.4,
    "stale_handoff": 0.5,
    "recovered_from_log": 0.6,
}


def run_gate_pipeline_v03(signals: dict[str, Any]) -> dict[str, Any]:
    result = run_gate_pipeline_v02(signals)
    return {
        **result,
        "version": "gate_pipeline_v03",
        "signal_weights": dict(SIGNAL_WEIGHTS_V03),
        "weighted_trace": build_weighted_trace_v03(signals),
    }


def build_weighted_trace_v03(signals: dict[str, Any]) -> list[str]:
    trace: list[str] = []
    confidence = signals.get("confidence")
    if confidence == "low":
        trace.append("confidence=low (0.8) -> strong hold signal")
    elif confidence == "high":
        trace.append("confidence=high (0.4) -> weak allow signal")
    elif confidence == "med":
        trace.append("confidence=med (0.0) -> neutral confidence signal")
    else:
        trace.append(f"confidence={confidence} (0.0) -> unknown confidence signal")

    if signals.get("stale_handoff") is True:
        trace.append("stale_handoff=true (0.5) -> medium escalate signal")
    else:
        trace.append("stale_handoff=false (0.0) -> no stale signal")

    if signals.get("recovered_from_log") is True:
        trace.append("recovered_from_log=true (0.6) -> medium manual_review signal")
    else:
        trace.append("recovered_from_log=false (0.0) -> no recovery signal")

    return trace
