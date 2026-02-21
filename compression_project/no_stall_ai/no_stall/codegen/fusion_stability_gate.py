from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from statistics import pstdev
from typing import Any, Dict, List, Mapping, Sequence
import json

from no_stall_ai.no_stall.codegen.fusion_cluster_detection import detect_fusion_clusters
from no_stall_ai.no_stall.codegen.fusion_transition_detector import detect_fusion_transitions


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_stability_index(
    clusters: Sequence[Mapping[str, Any]],
    transitions: Sequence[Mapping[str, Any]],
    success_series: Sequence[float] | None = None,
) -> float:
    # 1) cluster_stability
    cluster_stability = 0.5
    c_rows = [dict(c) for c in clusters if isinstance(c, Mapping)]
    if len(c_rows) >= 2:
        ranked = sorted(c_rows, key=lambda c: _safe_float(c.get("size")), reverse=True)[:2]
        d = abs(_safe_float(ranked[0].get("avg_success_rate")) - _safe_float(ranked[1].get("avg_success_rate")))
        cluster_stability = _clamp01(1.0 - d)

    # 2) transition_consistency
    transition_consistency = 0.5
    t_rows = [dict(t) for t in transitions if isinstance(t, Mapping)]
    if t_rows:
        keys: List[str] = []
        for t in t_rows[-5:]:
            reasons = t.get("reason") or []
            if isinstance(reasons, list):
                keys.append("|".join(sorted(str(x) for x in reasons)))
            else:
                keys.append(str(reasons))
        freq: Dict[str, int] = defaultdict(int)
        for k in keys:
            freq[k] += 1
        max_freq = max(freq.values()) if freq else 0
        transition_consistency = (max_freq / len(keys)) if keys else 0.5

    # 3) success_smoothness
    smoothness = 0.5
    s = [float(x) for x in (success_series or [])]
    if len(s) >= 3:
        vol = float(pstdev(s))
        smoothness = _clamp01(1.0 - min(1.0, vol / 0.20))

    index = (0.4 * cluster_stability) + (0.4 * transition_consistency) + (0.2 * smoothness)
    return _clamp01(index)


def apply_stability_gate(transition_prior: float, stability_index: float) -> float:
    factor = 0.5 + (0.5 * _clamp01(stability_index))
    return max(0.0, float(transition_prior)) * factor


def load_recent_fusion_signals(
    log_root: str | Path = "nostall_os/parallel_logs",
    max_rows: int = 1200,
    max_buckets: int = 14,
) -> Dict[str, Any]:
    root = Path(log_root)
    if not root.exists():
        return {"timeline": [], "clusters": [], "transitions": [], "success_series": []}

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

    if max_rows > 0:
        rows = rows[-max_rows:]

    bucket_combo: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: {"count": 0.0, "success": 0.0})
    )
    combo_stats: Dict[str, Dict[str, Any]] = {}
    modes = set()
    causes = set()

    for r in rows:
        ts = str(r.get("timestamp") or "")
        bucket = ts[:10] if len(ts) >= 10 else ""
        if not bucket:
            continue
        mode = str(r.get("fusion_mode_used") or r.get("strategy_mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        bucket_combo[bucket][combo]["count"] += 1.0
        if bool(r.get("success")):
            bucket_combo[bucket][combo]["success"] += 1.0
        modes.add(mode)
        causes.add(cause)
        row = combo_stats.setdefault(
            combo,
            {"mode": mode, "cause": cause, "terms": terms, "count": 0.0, "success": 0.0},
        )
        row["count"] += 1.0
        if bool(r.get("success")):
            row["success"] += 1.0

    timeline: List[Dict[str, Any]] = []
    for bucket in sorted(bucket_combo.keys())[-max_buckets:]:
        best_combo = ""
        best_count = -1.0
        best_success = 0.0
        for combo, st in bucket_combo[bucket].items():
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

    mode_idx = {m: i for i, m in enumerate(sorted(modes))}
    cause_idx = {c: i for i, c in enumerate(sorted(causes))}
    points: List[Dict[str, Any]] = []
    for c in combo_stats.values():
        count = _safe_float(c.get("count"))
        succ = _safe_float(c.get("success"))
        points.append(
            {
                "mode": c["mode"],
                "cause": c["cause"],
                "terms": c["terms"],
                "x": mode_idx.get(c["mode"], -1),
                "y": cause_idx.get(c["cause"], -1),
                "count": count,
                "success_rate": (succ / count) if count > 0 else 0.0,
            }
        )

    clusters = detect_fusion_clusters(points, min_samples=3, eps=0.18).get("clusters", [])
    transitions = detect_fusion_transitions(timeline, min_delta=0.12, min_count_jump=4.0).get(
        "fusion_transitions", []
    )
    success_series = [float(t.get("success_rate") or 0.0) for t in timeline]
    return {
        "timeline": timeline,
        "clusters": clusters,
        "transitions": transitions,
        "success_series": success_series,
    }

