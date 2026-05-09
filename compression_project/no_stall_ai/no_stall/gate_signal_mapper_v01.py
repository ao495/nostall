from __future__ import annotations

from typing import Any


VALID_CANDIDATES_V01 = ["hold", "escalate", "manual_review", "allow"]


def map_gate_signals_v01(signals: dict[str, Any]) -> dict[str, Any]:
    candidates = build_gate_candidates_v01(signals)
    return {
        "version": "gate_signal_mapper_v01",
        "signals": dict(signals),
        "candidates": candidates,
        "mapping_reason": build_mapping_reason_v01(signals=signals, candidates=candidates),
    }


def build_gate_candidates_v01(signals: dict[str, Any]) -> list[str]:
    candidates: list[str] = []
    if signals.get("confidence") == "low":
        _append_candidate(candidates, "hold")
    if signals.get("stale_handoff") is True:
        _append_candidate(candidates, "escalate")
    if signals.get("recovered_from_log") is True:
        _append_candidate(candidates, "manual_review")
    if signals.get("confidence") == "high":
        _append_candidate(candidates, "allow")
    return candidates


def build_mapping_reason_v01(*, signals: dict[str, Any], candidates: list[str]) -> str:
    if not candidates:
        return "no gate candidate mapped from signals"
    parts: list[str] = []
    if "hold" in candidates:
        parts.append(f"confidence={signals.get('confidence')} -> hold")
    if "escalate" in candidates:
        parts.append(f"stale_handoff={signals.get('stale_handoff')} -> escalate")
    if "manual_review" in candidates:
        parts.append(f"recovered_from_log={signals.get('recovered_from_log')} -> manual_review")
    if "allow" in candidates:
        parts.append(f"confidence={signals.get('confidence')} -> allow")
    return "; ".join(parts)


def _append_candidate(candidates: list[str], candidate: str) -> None:
    if candidate in VALID_CANDIDATES_V01 and candidate not in candidates:
        candidates.append(candidate)
