from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Mapping, Sequence
import json


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def detect_fusion_transitions(
    timeline: Sequence[Mapping[str, Any]],
    min_delta: float = 0.12,
    min_count_jump: float = 4.0,
) -> Dict[str, List[Dict[str, Any]]]:
    """Detect significant fusion timeline transitions using 3 lightweight rules."""
    rows = [dict(x) for x in timeline if isinstance(x, Mapping)]
    transitions: List[Dict[str, Any]] = []
    if len(rows) < 2:
        return {"fusion_transitions": transitions}

    for i in range(1, len(rows)):
        cur = rows[i]
        prev = rows[i - 1]
        combo_shift = str(cur.get("top_combo") or "") != str(prev.get("top_combo") or "")

        c_cur = _safe_float(cur.get("count"))
        c_prev = _safe_float(prev.get("count"))
        count_delta = c_cur - c_prev
        count_shift = abs(count_delta) >= float(min_count_jump)

        s_cur = _safe_float(cur.get("success_rate"))
        s_prev = _safe_float(prev.get("success_rate"))
        if i >= 2:
            s_prev2 = _safe_float(rows[i - 2].get("success_rate"))
            success_delta = (s_cur - s_prev) - (s_prev - s_prev2)
        else:
            success_delta = s_cur - s_prev
        success_shift = abs(success_delta) > float(min_delta)

        reasons: List[str] = []
        if combo_shift:
            reasons.append("combo_shift")
        if success_shift:
            reasons.append("success_shift")
        if count_shift:
            reasons.append("count_shift")

        if len(reasons) >= 2:
            transitions.append(
                {
                    "at": str(cur.get("bucket") or ""),
                    "before": str(prev.get("top_combo") or ""),
                    "after": str(cur.get("top_combo") or ""),
                    "success_delta": success_delta,
                    "count_delta": count_delta,
                    "reason": reasons,
                }
            )

    return {"fusion_transitions": transitions}


def _build_fusion_timeline_from_rows(rows: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    bucket_combo_stats: Dict[str, Dict[str, Dict[str, float]]] = {}
    for r in rows:
        ts = str(r.get("timestamp") or "")
        bucket = ts[:10] if len(ts) >= 10 else ""
        if not bucket:
            continue
        mode = str(r.get("fusion_mode_used") or r.get("strategy_mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        if bucket not in bucket_combo_stats:
            bucket_combo_stats[bucket] = {}
        if combo not in bucket_combo_stats[bucket]:
            bucket_combo_stats[bucket][combo] = {"count": 0.0, "success": 0.0}
        bucket_combo_stats[bucket][combo]["count"] += 1.0
        if bool(r.get("success")):
            bucket_combo_stats[bucket][combo]["success"] += 1.0

    timeline: List[Dict[str, Any]] = []
    for bucket in sorted(bucket_combo_stats.keys()):
        best_combo = ""
        best_count = -1.0
        best_success = 0.0
        for combo, st in bucket_combo_stats[bucket].items():
            c = _safe_float(st.get("count"))
            s = _safe_float(st.get("success"))
            if c > best_count:
                best_combo = combo
                best_count = c
                best_success = s
        timeline.append(
            {
                "bucket": bucket,
                "top_combo": best_combo,
                "count": best_count if best_count >= 0 else 0.0,
                "success_rate": (best_success / best_count) if best_count > 0 else 0.0,
            }
        )
    return timeline


def load_recent_fusion_timeline(log_root: str | Path = "nostall_os/parallel_logs", max_buckets: int = 14) -> List[Dict[str, Any]]:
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
            if obj.get("fusion_prior_used") is None:
                continue
            rows.append(dict(obj))
    timeline = _build_fusion_timeline_from_rows(rows)
    if max_buckets <= 0:
        return timeline
    return timeline[-max_buckets:]


def compute_transition_prior(
    timeline: Sequence[Mapping[str, Any]],
    min_delta: float = 0.12,
    min_count_jump: float = 4.0,
) -> Dict[str, Any]:
    transitions = detect_fusion_transitions(
        timeline=timeline,
        min_delta=min_delta,
        min_count_jump=min_count_jump,
    ).get("fusion_transitions", [])
    if not transitions:
        return {"transition_prior": 0.0, "transition_strength": 0.0, "latest_transition": None}

    latest = transitions[-1]
    success_delta = abs(_safe_float(latest.get("success_delta")))
    count_delta = abs(_safe_float(latest.get("count_delta")))
    combo_shift = 1.0 if "combo_shift" in (latest.get("reason") or []) else 0.0
    transition_strength = (success_delta * 0.5) + (count_delta * 0.05) + (combo_shift * 0.2)
    transition_prior = transition_strength / (1.0 + transition_strength)
    return {
        "transition_prior": transition_prior,
        "transition_strength": transition_strength,
        "latest_transition": latest,
    }
