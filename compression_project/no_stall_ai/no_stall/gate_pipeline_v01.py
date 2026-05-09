from __future__ import annotations

from typing import Any

from no_stall.gate_layer_v01 import resolve_gate_decision_v01
from no_stall.gate_signal_mapper_v01 import map_gate_signals_v01


def run_gate_pipeline_v01(signals: dict[str, Any]) -> dict[str, Any]:
    mapped = map_gate_signals_v01(signals)
    resolved = resolve_gate_decision_v01(
        {
            "signals": mapped["signals"],
            "candidates": mapped["candidates"],
        }
    )
    return {
        "version": "gate_pipeline_v01",
        "signals": mapped["signals"],
        "candidates": mapped["candidates"],
        "single_decision": resolved["single_decision"],
        "decision_reason": resolved["decision_reason"],
        "source_candidates": resolved["source_candidates"],
        "mapping_reason": mapped["mapping_reason"],
    }
