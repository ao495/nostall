from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping
import json


DEFAULT_SEQUENCE_STATE_PATH = Path("nostall_os/state/step_sequence_state.json")
DEFAULT_INTERACTION_STATE_PATH = Path("nostall_os/state/step_interaction_graph.json")
DEFAULT_WINDOW = 5


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def load_fusion_history_window(
    *,
    sequence_state_path: Path = DEFAULT_SEQUENCE_STATE_PATH,
    interaction_state_path: Path = DEFAULT_INTERACTION_STATE_PATH,
    window: int = DEFAULT_WINDOW,
) -> list[dict[str, Any]]:
    seq_state = _load_json(sequence_state_path)
    inter_state = _load_json(interaction_state_path)
    seq_recent = [x for x in seq_state.get("recent", []) if isinstance(x, Mapping)]
    inter_recent = [x for x in inter_state.get("recent", []) if isinstance(x, Mapping)]
    merged = list(seq_recent) + list(inter_recent)
    compact: list[dict[str, Any]] = []
    for item in merged[-max(1, int(window)) :]:
        compact.append(
            {
                "mode": str(item.get("strategy_mode") or "unknown"),
                "cause": str(item.get("router_cause") or item.get("router_dominant_cause") or "unknown"),
                "failure_type": str(item.get("failure_type") or "unknown"),
            }
        )
    return compact


def compute_fusion_score(
    mode: str,
    cause: str,
    reward_terms: Mapping[str, float],
    history_window: list[dict[str, Any]],
) -> float:
    rows = [r for r in history_window if isinstance(r, Mapping)]
    if not rows:
        reward_mag = sum(abs(_safe_float(v) or 0.0) for v in reward_terms.values()) / max(1, len(reward_terms))
        return _clamp((reward_mag - 0.5), -1.0, 1.0)

    mode_match = sum(1.0 for r in rows if str(r.get("mode") or "unknown") == str(mode or "unknown")) / len(rows)
    cause_match = sum(1.0 for r in rows if str(r.get("cause") or "unknown") == str(cause or "unknown")) / len(rows)
    recent_fail = sum(
        1.0
        for r in rows
        if str(r.get("failure_type") or "none") not in {"none", "unknown"}
    ) / len(rows)
    reward_mag = sum(abs(_safe_float(v) or 0.0) for v in reward_terms.values()) / max(1, len(reward_terms))
    raw = (0.45 * mode_match) + (0.35 * cause_match) + (0.20 * reward_mag) - (0.15 * recent_fail)
    centered = raw - 0.5
    # Self-normalization keeps fusion prior bounded while preserving sign/magnitude ordering.
    normalized = centered / (1.0 + abs(centered))
    return _clamp(normalized, -1.0, 1.0)
