from __future__ import annotations

from typing import Any


DECISION_PRIORITY_V01 = ["hold", "escalate", "manual_review", "allow"]
VALID_DECISIONS_V01 = set(DECISION_PRIORITY_V01)


def resolve_gate_decision_v01(gate_input: dict[str, Any]) -> dict[str, Any]:
    candidates = normalize_candidates_v01(gate_input.get("candidates"))
    selected = select_single_decision_v01(candidates)
    return {
        "version": "gate_layer_v01",
        "single_decision": selected,
        "decision_reason": build_decision_reason_v01(
            selected=selected,
            signals=gate_input.get("signals"),
            source_candidates=candidates,
        ),
        "source_candidates": candidates,
    }


def select_single_decision_v01(candidates: list[str]) -> str:
    candidate_set = set(candidates)
    for decision in DECISION_PRIORITY_V01:
        if decision in candidate_set:
            return decision
    return "hold"


def normalize_candidates_v01(raw: Any) -> list[str]:
    if not isinstance(raw, list):
        return []
    normalized: list[str] = []
    for item in raw:
        candidate = str(item).strip()
        if candidate in VALID_DECISIONS_V01 and candidate not in normalized:
            normalized.append(candidate)
    return normalized


def build_decision_reason_v01(
    *,
    selected: str,
    signals: Any,
    source_candidates: list[str],
) -> str:
    if selected == "hold" and "hold" not in source_candidates:
        return "hold selected because no valid candidate was provided"
    signal_parts = build_signal_reason_parts_v01(signals)
    candidate_text = ", ".join(source_candidates) if source_candidates else "none"
    signal_text = "; ".join(signal_parts) if signal_parts else "no signals provided"
    return f"{selected} selected from candidates [{candidate_text}]; {signal_text}"


def build_signal_reason_parts_v01(signals: Any) -> list[str]:
    if not isinstance(signals, dict):
        return []
    parts: list[str] = []
    for key in ["confidence", "stale_handoff", "recovered_from_log"]:
        if key in signals:
            parts.append(f"{key}={signals.get(key)}")
    return parts
