from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence
import json


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_pattern_temporal_weight(history: Sequence[Mapping[str, Any]]) -> float:
    """
    Compute temporal weight with continuity bonus.
    history: chronological list, last item is most recent.
    """
    rows = [dict(h) for h in history if isinstance(h, Mapping)]
    if not rows:
        return 0.0

    latest = rows[-1]
    base = (0.5 * _safe_float(latest.get("stability_score"))) + (
        0.3 * _safe_float(latest.get("transition_support"))
    )

    streak = 1
    latest_id = str(latest.get("pattern_id") or "")
    if latest_id:
        for item in reversed(rows[:-1]):
            if str(item.get("pattern_id") or "") == latest_id:
                streak += 1
            else:
                break

    continuity_bonus = min(0.3, 0.05 * streak)
    weight = base + (0.2 * continuity_bonus)
    return _clamp01(weight)


def load_recent_pattern_history(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_items: int = 30,
) -> List[Dict[str, Any]]:
    root = Path(log_root)
    if not root.exists():
        return []

    rows: List[Dict[str, Any]] = []
    for path in sorted(root.rglob("step_logic_metrics_*.jsonl")):
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            text = line.strip()
            if not text:
                continue
            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, Mapping):
                continue
            pattern_id = str(obj.get("fusion_stable_pattern_top_id") or "")
            if not pattern_id:
                continue
            rows.append(
                {
                    "timestamp": str(obj.get("timestamp") or ""),
                    "pattern_id": pattern_id,
                    "stability_score": _safe_float(obj.get("fusion_stability_index")),
                    "transition_support": _safe_float(obj.get("fusion_transition_prior_used")),
                }
            )

    rows.sort(key=lambda r: str(r.get("timestamp") or ""))
    if max_items > 0:
        rows = rows[-max_items:]
    return rows
