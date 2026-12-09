from __future__ import annotations

from typing import Any

from no_stall.gate_layer_v01 import DECISION_PRIORITY_V01
from no_stall.gate_pipeline_v01 import run_gate_pipeline_v01


def run_gate_pipeline_v02(signals: dict[str, Any]) -> dict[str, Any]:
    result = run_gate_pipeline_v01(signals)
    return {
        **result,
        "version": "gate_pipeline_v02",
        "decision_trace": build_decision_trace_v02(result),
        "priority_trace": build_priority_trace_v02(result.get("candidates", [])),
    }


def build_decision_trace_v02(result: dict[str, Any]) -> list[str]:
    trace: list[str] = []
    mapping_reason = str(result.get("mapping_reason") or "")
    if mapping_reason and mapping_reason != "no gate candidate mapped from signals":
        trace.extend(part.strip() for part in mapping_reason.split(";") if part.strip())
    else:
        trace.append("no gate candidate mapped from signals")

    candidates = [str(candidate) for candidate in result.get("candidates", [])]
    selected = str(result.get("single_decision") or "hold")
    if candidates:
        trace.append(build_priority_win_line_v02(selected=selected, candidates=candidates))
    else:
        trace.append("fail-safe: no valid candidates -> hold")
    return trace


def build_priority_trace_v02(candidates: list[Any]) -> list[str]:
    candidate_set = {str(candidate) for candidate in candidates}
    trace: list[str] = []
    for decision in DECISION_PRIORITY_V01:
        if decision in candidate_set:
            trace.append(f"{decision}: present")
        else:
            trace.append(f"{decision}: absent")
    return trace


def build_priority_win_line_v02(*, selected: str, candidates: list[str]) -> str:
    if len(candidates) == 1:
        return f"priority rule: {selected} selected as only candidate"
    ordered = [decision for decision in DECISION_PRIORITY_V01 if decision in set(candidates)]
    if selected == ordered[0]:
        return f"priority rule: {selected} wins over {', '.join(ordered[1:])}"
    return f"priority rule: {selected} selected from {', '.join(candidates)}"
