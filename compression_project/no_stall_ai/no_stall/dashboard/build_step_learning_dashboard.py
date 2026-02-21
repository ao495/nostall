from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from no_stall_ai.no_stall.codegen.beta_seq_xp import load_beta_seq_xp
from no_stall_ai.no_stall.codegen.beta_seq_meta import load_beta_seq_meta
from no_stall_ai.no_stall.codegen.beta_seq_hyper_meta import load_beta_seq_hyper_meta
from no_stall_ai.no_stall.codegen.interaction_gamma_xp import load_interaction_gamma_xp
from no_stall_ai.no_stall.codegen.interaction_gamma_hyper_meta import load_interaction_gamma_hyper_meta
from no_stall_ai.no_stall.codegen.interaction_gamma_reward_meta import load_interaction_gamma_reward_meta
from no_stall_ai.no_stall.codegen.interaction_gamma_reward_hyper import load_interaction_gamma_reward_hyper
from no_stall_ai.no_stall.codegen.fusion_cluster_detection import detect_fusion_clusters
from no_stall_ai.no_stall.codegen.fusion_transition_detector import detect_fusion_transitions
from no_stall_ai.no_stall.codegen.multi_pattern_stability_engine import compute_stable_patterns
from no_stall_ai.no_stall.codegen.lambda_seq_xp import load_lambda_seq_xp, success_rate as lambda_xp_rate
from no_stall_ai.no_stall.codegen.step_patch_xp import load_xp_state, success_rate


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _bucket(ts: str, bucket_type: str) -> str:
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    if bucket_type == "hour":
        return dt.strftime("%Y-%m-%d %H:00")
    return dt.strftime("%Y-%m-%d")


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, Mapping):
            rows.append(dict(obj))
    return rows


def resolve_inputs(explicit_inputs: Sequence[str], log_root: str) -> List[Path]:
    files: List[Path] = []
    for item in explicit_inputs:
        p = Path(item)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("step_logic_metrics_*.jsonl")))
            files.extend(sorted(p.rglob("step_logic_metrics_*.json")))
            files.extend(sorted(p.rglob("step_sequence_patterns_*.jsonl")))
            files.extend(sorted(p.rglob("step_sequence_patterns_*.json")))
            files.extend(sorted(p.rglob("step_interaction_edges_*.jsonl")))
            files.extend(sorted(p.rglob("step_interaction_edges_*.json")))
    root = Path(log_root)
    if root.exists():
        files.extend(sorted(root.rglob("step_logic_metrics_*.jsonl")))
        files.extend(sorted(root.rglob("step_logic_metrics_*.json")))
        files.extend(sorted(root.rglob("step_sequence_patterns_*.jsonl")))
        files.extend(sorted(root.rglob("step_sequence_patterns_*.json")))
        files.extend(sorted(root.rglob("step_interaction_edges_*.jsonl")))
        files.extend(sorted(root.rglob("step_interaction_edges_*.json")))
    return list(dict.fromkeys(files))


def collect_records(files: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in files:
        if not path.exists():
            continue
        if path.suffix.lower() == ".jsonl":
            rows.extend(_read_jsonl(path))
        elif path.suffix.lower() == ".json":
            try:
                obj = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(obj, list):
                rows.extend([dict(x) for x in obj if isinstance(x, Mapping)])
            elif isinstance(obj, Mapping):
                rows.append(dict(obj))
    return rows


def collect_sequence_records(files: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in files:
        if not path.exists():
            continue
        if "step_sequence_patterns_" not in path.name:
            continue
        if path.suffix.lower() == ".jsonl":
            rows.extend(_read_jsonl(path))
        elif path.suffix.lower() == ".json":
            try:
                obj = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(obj, list):
                rows.extend([dict(x) for x in obj if isinstance(x, Mapping)])
            elif isinstance(obj, Mapping):
                rows.append(dict(obj))
    return rows


def collect_interaction_records(files: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in files:
        if not path.exists():
            continue
        if "step_interaction_edges_" not in path.name:
            continue
        if path.suffix.lower() == ".jsonl":
            rows.extend(_read_jsonl(path))
        elif path.suffix.lower() == ".json":
            try:
                obj = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(obj, list):
                rows.extend([dict(x) for x in obj if isinstance(x, Mapping)])
            elif isinstance(obj, Mapping):
                rows.append(dict(obj))
    return rows


def _rate(values: Iterable[bool]) -> float | None:
    vals = list(values)
    if not vals:
        return None
    return sum(1.0 if v else 0.0 for v in vals) / len(vals)


def build_payload(
    records: Sequence[Mapping[str, Any]],
    sequence_records: Sequence[Mapping[str, Any]] | None = None,
    interaction_records: Sequence[Mapping[str, Any]] | None = None,
    bucket_type: str = "day",
    xp_path: str | Path = "nostall_os/state/step_patch_strategy_xp.json",
    lambda_xp_path: str | Path = "nostall_os/state/lambda_seq_xp.json",
    beta_xp_path: str | Path = "nostall_os/state/beta_seq_xp.json",
    beta_meta_path: str | Path = "nostall_os/state/beta_seq_meta.json",
    beta_hyper_path: str | Path = "nostall_os/state/beta_seq_hyper_xp.json",
    interaction_gamma_xp_path: str | Path = "nostall_os/state/interaction_gamma_xp.json",
    interaction_gamma_hyper_path: str | Path = "nostall_os/state/interaction_gamma_hyper_xp.json",
    interaction_gamma_reward_meta_path: str | Path = "nostall_os/state/interaction_gamma_reward_meta.json",
    interaction_gamma_reward_hyper_path: str | Path = "nostall_os/state/interaction_gamma_reward_hyper.json",
) -> Dict[str, Any]:
    # Panel 1: trends
    bucket_rows: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    for rec in records:
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            bucket_rows[b].append(rec)
    buckets = sorted(bucket_rows.keys())
    trends = []
    for b in buckets:
        rows = bucket_rows[b]
        trend_success_rate = _rate(bool(r.get("success")) for r in rows if r.get("success") is not None)
        schema_match = _rate(bool(r.get("output_schema_ok")) for r in rows if r.get("output_schema_ok") is not None)
        constraint_violation = _rate(
            str(r.get("failure_type") or "").startswith("constraint_violation")
            for r in rows
        )
        fallback_usage = _rate(bool(r.get("safe_fallback_used")) for r in rows if r.get("safe_fallback_used") is not None)
        trends.append(
            {
                "bucket": b,
                "success_rate": trend_success_rate,
                "schema_match_rate": schema_match,
                "constraint_violation_rate": constraint_violation,
                "fallback_usage_rate": fallback_usage,
            }
        )

    # Panel 2: Node x failure
    failures = sorted({str(r.get("failure_type") or "unknown") for r in records})
    nodes = sorted({str(r.get("node") or "unknown") for r in records})
    node_failure_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for rec in records:
        node_failure_counts[str(rec.get("node") or "unknown")][str(rec.get("failure_type") or "unknown")] += 1
    node_failure_matrix = [[node_failure_counts[n].get(f, 0) for f in failures] for n in nodes]

    # Panel 3: Mini success matrix
    minis = sorted({str(r.get("mini_id") or "unknown") for r in records})
    mini_summary = []
    for mini in minis:
        rows = [r for r in records if str(r.get("mini_id") or "unknown") == mini]
        mini_summary.append(
            {
                "mini_id": mini,
                "success_rate": _rate(bool(r.get("success")) for r in rows if r.get("success") is not None),
                "schema_match_rate": _rate(
                    bool(r.get("output_schema_ok")) for r in rows if r.get("output_schema_ok") is not None
                ),
                "fallback_rate": _rate(
                    bool(r.get("safe_fallback_used")) for r in rows if r.get("safe_fallback_used") is not None
                ),
            }
        )

    # Panel 4: Patch effect
    patch_rows = [r for r in records if str(r.get("mini_id") or "") in {"context_runner", "env_hook", "gateway_step_filler", "step_filler"}]
    patch_effect = {
        "samples": len(patch_rows),
        "success_rate": _rate(bool(r.get("success")) for r in patch_rows if r.get("success") is not None),
        "fallback_rate": _rate(bool(r.get("safe_fallback_used")) for r in patch_rows if r.get("safe_fallback_used") is not None),
    }

    # Mode x FailureType heatmap
    modes = sorted({str(r.get("strategy_mode") or "unknown") for r in records})
    failure_types = sorted({str(r.get("failure_type") or "none") for r in records})
    mode_failure_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for rec in records:
        mode_failure_counts[str(rec.get("strategy_mode") or "unknown")][str(rec.get("failure_type") or "none")] += 1
    mode_failure_matrix = [[mode_failure_counts[m].get(ft, 0) for ft in failure_types] for m in modes]

    # Router cause x step metrics
    causes = sorted({str(r.get("router_dominant_cause") or "") for r in records if str(r.get("router_dominant_cause") or "")})
    cause_metrics = []
    for cause in causes:
        rows = [r for r in records if str(r.get("router_dominant_cause") or "") == cause]
        cause_metrics.append(
            {
                "cause": cause,
                "samples": len(rows),
                "step_success_rate": _rate(bool(r.get("success")) for r in rows if r.get("success") is not None),
                "schema_match_rate": _rate(
                    bool(r.get("output_schema_ok")) for r in rows if r.get("output_schema_ok") is not None
                ),
                "fallback_usage_rate": _rate(
                    bool(r.get("safe_fallback_used")) for r in rows if r.get("safe_fallback_used") is not None
                ),
            }
        )

    # Cause x RouterMode matrix
    router_modes = sorted({str(r.get("router_mode") or "") for r in records if str(r.get("router_mode") or "")})
    cause_mode_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for rec in records:
        cause = str(rec.get("router_dominant_cause") or "")
        mode = str(rec.get("router_mode") or "")
        if cause and mode:
            cause_mode_counts[cause][mode] += 1
    cause_mode_matrix = [[cause_mode_counts[c].get(m, 0) for m in router_modes] for c in causes]

    # Patch effect by router cause
    patch_effect_by_cause = []
    for cause in causes:
        rows = [r for r in records if str(r.get("router_dominant_cause") or "") == cause]
        with_fb = [r for r in rows if bool(r.get("safe_fallback_used"))]
        without_fb = [r for r in rows if not bool(r.get("safe_fallback_used"))]
        patch_effect_by_cause.append(
            {
                "cause": cause,
                "fallback_success_rate": _rate(bool(r.get("success")) for r in with_fb if r.get("success") is not None),
                "non_fallback_success_rate": _rate(
                    bool(r.get("success")) for r in without_fb if r.get("success") is not None
                ),
                "fallback_rate": _rate(
                    bool(r.get("safe_fallback_used")) for r in rows if r.get("safe_fallback_used") is not None
                ),
            }
        )

    # Patch strategy effectiveness
    strategies = sorted({str(r.get("patch_strategy") or "none") for r in records})
    strategy_success = {}
    strategy_violation = {}
    strategy_fallback = {}
    strategy_failure_type: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for strategy in strategies:
        rows = [r for r in records if str(r.get("patch_strategy") or "none") == strategy]
        strategy_success[strategy] = _rate(bool(r.get("success")) for r in rows if r.get("success") is not None)
        strategy_violation[strategy] = _rate(
            str(r.get("failure_type") or "").startswith("constraint_violation") for r in rows
        )
        strategy_fallback[strategy] = _rate(
            bool(r.get("safe_fallback_used")) for r in rows if r.get("safe_fallback_used") is not None
        )
        for r in rows:
            strategy_failure_type[strategy][str(r.get("failure_type") or "none")] += 1
    xp_state_raw = load_xp_state(path=Path(xp_path), strategies=strategies)
    xp_state = {
        key: {
            "success": float(val.get("success", 0.0)),
            "fail": float(val.get("fail", 0.0)),
            "wins": float(val.get("wins", val.get("success", 0.0))),
            "losses": float(val.get("losses", val.get("fail", 0.0))),
            "alpha": float(val.get("alpha", 0.15)),
            "decay": float(val.get("decay", 0.98)),
            "trials": float(val.get("success", 0.0)) + float(val.get("fail", 0.0)),
            "rate": success_rate(val),
        }
        for key, val in xp_state_raw.items()
    }
    # XP timeline from step log history
    strategy_bucket_stats: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: {"success": 0.0, "count": 0.0})
    )
    for rec in records:
        bucket = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if not bucket:
            continue
        strategy = str(rec.get("patch_strategy") or "none")
        strategy_bucket_stats[bucket][strategy]["count"] += 1.0
        strategy_bucket_stats[bucket][strategy]["success"] += (
            1.0 if bool(rec.get("success")) else 0.0
        )
    xp_timeline = []
    for bucket in sorted(strategy_bucket_stats.keys()):
        per_strategy = {}
        for strategy, stats in strategy_bucket_stats[bucket].items():
            count = float(stats.get("count", 0.0))
            success = float(stats.get("success", 0.0))
            per_strategy[strategy] = {
                "trials": count,
                "success_rate": (success / count) if count > 0 else 0.0,
            }
        xp_timeline.append({"bucket": bucket, "strategies": per_strategy})

    seq_rows = list(sequence_records or [])
    seq_top_map: Dict[str, Dict[str, float]] = defaultdict(lambda: {"success": 0.0, "count": 0.0, "rate": 0.0})
    seq_patch_matrix: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    seq_failure_heatmap: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in seq_rows:
        key = str(row.get("sequence_key") or "unknown")
        ok = bool(row.get("final_success"))
        strategy = str(row.get("patch_strategy") or "none")
        seq_top_map[key]["count"] += 1.0
        seq_top_map[key]["success"] += 1.0 if ok else 0.0
        seq_patch_matrix[key][strategy] += 1
        seq = row.get("sequence", [])
        if isinstance(seq, list):
            for step in seq:
                if isinstance(step, Mapping):
                    ft = str(step.get("failure_type") or "unknown")
                    seq_failure_heatmap[key][ft] += 1
    for _, v in seq_top_map.items():
        c = float(v.get("count", 0.0))
        s = float(v.get("success", 0.0))
        v["rate"] = (s / c) if c > 0 else 0.0
    top_sequences = [
        {"sequence_key": k, **v}
        for k, v in sorted(seq_top_map.items(), key=lambda kv: (kv[1]["rate"], kv[1]["count"]), reverse=True)[:20]
    ]
    interaction_rows = list(interaction_records or [])
    interaction_edge_stats: Dict[str, Dict[str, float]] = defaultdict(
        lambda: {"success": 0.0, "fail": 0.0, "count": 0.0, "success_rate": 0.0}
    )
    interaction_patch: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in interaction_rows:
        edges = row.get("edges", [])
        if not isinstance(edges, list):
            continue
        strategy = str(row.get("patch_strategy") or "none")
        ok = bool(row.get("success"))
        for edge in edges:
            edge_key = str(edge or "unknown")
            stat = interaction_edge_stats[edge_key]
            stat["count"] += 1.0
            if ok:
                stat["success"] += 1.0
            else:
                stat["fail"] += 1.0
            interaction_patch[edge_key][strategy] += 1
    for stat in interaction_edge_stats.values():
        c = float(stat.get("count", 0.0))
        s = float(stat.get("success", 0.0))
        stat["success_rate"] = (s / c) if c > 0 else 0.0
    interaction_top_edges = [
        {"edge": edge, **vals}
        for edge, vals in sorted(
            interaction_edge_stats.items(),
            key=lambda kv: (kv[1]["success_rate"], kv[1]["count"]),
            reverse=True,
        )[:30]
    ]

    # Lambda sequence statistics
    lambda_values = [
        _safe_float(r.get("lambda_seq_used"))
        for r in records
        if _safe_float(r.get("lambda_seq_used")) is not None
    ]
    lambda_by_mode: Dict[str, List[float]] = defaultdict(list)
    lambda_by_cause: Dict[str, List[float]] = defaultdict(list)
    lambda_timeline_rows: Dict[str, List[float]] = defaultdict(list)
    lambda_success_pairs = []
    for rec in records:
        lam = _safe_float(rec.get("lambda_seq_used"))
        if lam is None:
            continue
        mode = str(rec.get("strategy_mode") or "unknown")
        cause = str(rec.get("router_dominant_cause") or "unknown")
        lambda_by_mode[mode].append(lam)
        lambda_by_cause[cause].append(lam)
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            lambda_timeline_rows[b].append(lam)
        if rec.get("success") is not None:
            lambda_success_pairs.append((lam, 1.0 if bool(rec.get("success")) else 0.0))

    lambda_seq_stats = {
        "count": len(lambda_values),
        "avg": (sum(lambda_values) / len(lambda_values)) if lambda_values else None,
        "min": min(lambda_values) if lambda_values else None,
        "max": max(lambda_values) if lambda_values else None,
    }
    lambda_seq_by_mode = {
        k: (sum(v) / len(v)) if v else None
        for k, v in lambda_by_mode.items()
    }
    lambda_seq_by_cause = {
        k: (sum(v) / len(v)) if v else None
        for k, v in lambda_by_cause.items()
    }
    lambda_seq_timeline = [
        {"bucket": b, "lambda_avg": (sum(vals) / len(vals)) if vals else None}
        for b, vals in sorted(lambda_timeline_rows.items())
    ]
    lambda_xp_state = load_lambda_seq_xp(path=Path(lambda_xp_path))
    lambda_xp_by_mode = {}
    for mode_key, row in (lambda_xp_state.get("by_mode", {}) or {}).items():
        lambda_xp_by_mode[str(mode_key)] = {
            "xp": _safe_float(row.get("xp")),
            "count": _safe_float(row.get("count")),
            "success_rate": lambda_xp_rate(row),
            "alpha": _safe_float(row.get("alpha")),
            "decay": _safe_float(row.get("decay")),
        }
    lambda_xp_by_cause = {}
    for cause_key, row in (lambda_xp_state.get("by_cause", {}) or {}).items():
        lambda_xp_by_cause[str(cause_key)] = {
            "xp": _safe_float(row.get("xp")),
            "count": _safe_float(row.get("count")),
            "success_rate": lambda_xp_rate(row),
            "alpha": _safe_float(row.get("alpha")),
            "decay": _safe_float(row.get("decay")),
        }
    lambda_xp_timeline = lambda_seq_timeline
    lambda_success_corr = None
    if len(lambda_success_pairs) >= 2:
        xs = [x for x, _ in lambda_success_pairs]
        ys = [y for _, y in lambda_success_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            lambda_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)

    beta_mode_values = []
    beta_cause_values = []
    beta_timeline_rows: Dict[str, List[float]] = defaultdict(list)
    beta_success_pairs = []
    for rec in records:
        bm = _safe_float(rec.get("beta_mode_used"))
        bc = _safe_float(rec.get("beta_cause_used"))
        if bm is not None:
            beta_mode_values.append(bm)
        if bc is not None:
            beta_cause_values.append(bc)
        if bm is not None and bc is not None:
            avg_beta = (bm + bc) / 2.0
            b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
            if b:
                beta_timeline_rows[b].append(avg_beta)
            if rec.get("success") is not None:
                beta_success_pairs.append((avg_beta, 1.0 if bool(rec.get("success")) else 0.0))
    beta_seq_correlation = None
    if len(beta_success_pairs) >= 2:
        xs = [x for x, _ in beta_success_pairs]
        ys = [y for _, y in beta_success_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            beta_seq_correlation = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)

    beta_xp_state = load_beta_seq_xp(path=Path(beta_xp_path))
    beta_seq_xp_by_mode = {
        str(k): {
            "xp": _safe_float(v.get("xp")),
            "count": _safe_float(v.get("count")),
            "success": _safe_float(v.get("success")),
            "fail": _safe_float(v.get("fail")),
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
        }
        for k, v in (beta_xp_state.get("beta_mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    beta_seq_xp_by_cause = {
        str(k): {
            "xp": _safe_float(v.get("xp")),
            "count": _safe_float(v.get("count")),
            "success": _safe_float(v.get("success")),
            "fail": _safe_float(v.get("fail")),
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
        }
        for k, v in (beta_xp_state.get("beta_cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    beta_seq_xp_timeline = [
        {"bucket": b, "beta_avg": (sum(vals) / len(vals)) if vals else None}
        for b, vals in sorted(beta_timeline_rows.items())
    ]
    beta_meta_state = load_beta_seq_meta(path=Path(beta_meta_path))
    beta_meta_by_mode = {
        str(k): {
            "base_beta": _safe_float(v.get("base_beta")),
            "beta_gain": _safe_float(v.get("beta_gain")),
            "xp": _safe_float(v.get("xp")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (beta_meta_state.get("mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    beta_meta_by_cause = {
        str(k): {
            "base_beta": _safe_float(v.get("base_beta")),
            "beta_gain": _safe_float(v.get("beta_gain")),
            "xp": _safe_float(v.get("xp")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (beta_meta_state.get("cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    beta_hyper_state = load_beta_seq_hyper_meta(path=Path(beta_hyper_path))
    beta_hyper_by_mode = {
        str(k): {
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
            "xp_alpha": _safe_float(v.get("xp_alpha")),
            "xp_decay": _safe_float(v.get("xp_decay")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (beta_hyper_state.get("mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    beta_hyper_by_cause = {
        str(k): {
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
            "xp_alpha": _safe_float(v.get("xp_alpha")),
            "xp_decay": _safe_float(v.get("xp_decay")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (beta_hyper_state.get("cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    gamma_values = []
    gamma_by_mode_raw: Dict[str, List[float]] = defaultdict(list)
    gamma_by_cause_raw: Dict[str, List[float]] = defaultdict(list)
    gamma_timeline_rows: Dict[str, List[float]] = defaultdict(list)
    gamma_success_pairs = []
    for rec in records:
        g = _safe_float(rec.get("gamma_final_used"))
        if g is None:
            continue
        gamma_values.append(g)
        mode = str(rec.get("strategy_mode") or "unknown")
        cause = str(rec.get("router_dominant_cause") or "unknown")
        gamma_by_mode_raw[mode].append(g)
        gamma_by_cause_raw[cause].append(g)
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            gamma_timeline_rows[b].append(g)
        if rec.get("success") is not None:
            gamma_success_pairs.append((g, 1.0 if bool(rec.get("success")) else 0.0))
    interaction_gamma_by_mode = {
        k: (sum(v) / len(v)) if v else None for k, v in gamma_by_mode_raw.items()
    }
    interaction_gamma_by_cause = {
        k: (sum(v) / len(v)) if v else None for k, v in gamma_by_cause_raw.items()
    }
    interaction_gamma_timeline = [
        {"bucket": b, "gamma_avg": (sum(vals) / len(vals)) if vals else None}
        for b, vals in sorted(gamma_timeline_rows.items())
    ]
    interaction_gamma_success_corr = None
    if len(gamma_success_pairs) >= 2:
        xs = [x for x, _ in gamma_success_pairs]
        ys = [y for _, y in gamma_success_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            interaction_gamma_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    interaction_gamma_xp_state = load_interaction_gamma_xp(path=Path(interaction_gamma_xp_path))
    interaction_gamma_xp_by_mode = {
        str(k): {
            "xp": _safe_float(v.get("xp")),
            "trials": _safe_float(v.get("trials")),
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
        }
        for k, v in (interaction_gamma_xp_state.get("mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    interaction_gamma_xp_by_cause = {
        str(k): {
            "xp": _safe_float(v.get("xp")),
            "trials": _safe_float(v.get("trials")),
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
        }
        for k, v in (interaction_gamma_xp_state.get("cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    interaction_gamma_hyper_state = load_interaction_gamma_hyper_meta(path=Path(interaction_gamma_hyper_path))
    interaction_gamma_hyper_by_mode = {
        str(k): {
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
            "xp_alpha": _safe_float(v.get("xp_alpha")),
            "xp_decay": _safe_float(v.get("xp_decay")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (interaction_gamma_hyper_state.get("mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    interaction_gamma_hyper_by_cause = {
        str(k): {
            "alpha": _safe_float(v.get("alpha")),
            "decay": _safe_float(v.get("decay")),
            "xp_alpha": _safe_float(v.get("xp_alpha")),
            "xp_decay": _safe_float(v.get("xp_decay")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (interaction_gamma_hyper_state.get("cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    gamma_hyper_timeline_rows: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {"alpha": [], "decay": []}
    )
    gamma_hyper_alpha_pairs = []
    gamma_hyper_decay_pairs = []
    for rec in records:
        a = _safe_float(rec.get("gamma_alpha_mode_used"))
        d = _safe_float(rec.get("gamma_decay_mode_used"))
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            if a is not None:
                gamma_hyper_timeline_rows[b]["alpha"].append(a)
            if d is not None:
                gamma_hyper_timeline_rows[b]["decay"].append(d)
        if rec.get("success") is not None:
            y = 1.0 if bool(rec.get("success")) else 0.0
            if a is not None:
                gamma_hyper_alpha_pairs.append((a, y))
            if d is not None:
                gamma_hyper_decay_pairs.append((d, y))
    interaction_gamma_hyper_timeline = [
        {
            "bucket": b,
            "alpha_avg": (
                sum(vals.get("alpha", [])) / len(vals.get("alpha", []))
                if vals.get("alpha")
                else None
            ),
            "decay_avg": (
                sum(vals.get("decay", [])) / len(vals.get("decay", []))
                if vals.get("decay")
                else None
            ),
        }
        for b, vals in sorted(gamma_hyper_timeline_rows.items())
    ]
    interaction_gamma_hyper_alpha_corr = None
    interaction_gamma_hyper_decay_corr = None
    if len(gamma_hyper_alpha_pairs) >= 2:
        xs = [x for x, _ in gamma_hyper_alpha_pairs]
        ys = [y for _, y in gamma_hyper_alpha_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            interaction_gamma_hyper_alpha_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    if len(gamma_hyper_decay_pairs) >= 2:
        xs = [x for x, _ in gamma_hyper_decay_pairs]
        ys = [y for _, y in gamma_hyper_decay_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            interaction_gamma_hyper_decay_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    interaction_gamma_reward_state = load_interaction_gamma_reward_meta(
        path=Path(interaction_gamma_reward_meta_path)
    )
    interaction_gamma_reward_by_mode = {
        str(k): {
            "success_gain": _safe_float(v.get("reward_gain_success")),
            "failure_gain": _safe_float(v.get("reward_gain_failure")),
            "drift_gain": _safe_float(v.get("reward_gain_drift")),
            "violation_gain": _safe_float(v.get("reward_gain_violation")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (interaction_gamma_reward_state.get("mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    interaction_gamma_reward_by_cause = {
        str(k): {
            "success_gain": _safe_float(v.get("reward_gain_success")),
            "failure_gain": _safe_float(v.get("reward_gain_failure")),
            "drift_gain": _safe_float(v.get("reward_gain_drift")),
            "violation_gain": _safe_float(v.get("reward_gain_violation")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (interaction_gamma_reward_state.get("cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    reward_timeline_rows: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {"success": [], "failure": [], "drift": [], "violation": []}
    )
    reward_pairs = []
    for rec in records:
        s = _safe_float(rec.get("gamma_reward_success_used"))
        f = _safe_float(rec.get("gamma_reward_failure_used"))
        d = _safe_float(rec.get("gamma_reward_drift_used"))
        v = _safe_float(rec.get("gamma_reward_violation_used"))
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            if s is not None:
                reward_timeline_rows[b]["success"].append(s)
            if f is not None:
                reward_timeline_rows[b]["failure"].append(f)
            if d is not None:
                reward_timeline_rows[b]["drift"].append(d)
            if v is not None:
                reward_timeline_rows[b]["violation"].append(v)
        if rec.get("success") is not None and s is not None:
            reward_pairs.append((s, 1.0 if bool(rec.get("success")) else 0.0))
    interaction_gamma_reward_timeline = [
        {
            "bucket": b,
            "success_gain_avg": (sum(vals["success"]) / len(vals["success"])) if vals["success"] else None,
            "failure_gain_avg": (sum(vals["failure"]) / len(vals["failure"])) if vals["failure"] else None,
            "drift_gain_avg": (sum(vals["drift"]) / len(vals["drift"])) if vals["drift"] else None,
            "violation_gain_avg": (sum(vals["violation"]) / len(vals["violation"])) if vals["violation"] else None,
        }
        for b, vals in sorted(reward_timeline_rows.items())
    ]
    interaction_gamma_reward_corr = None
    if len(reward_pairs) >= 2:
        xs = [x for x, _ in reward_pairs]
        ys = [y for _, y in reward_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            interaction_gamma_reward_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    interaction_gamma_reward_hyper_state = load_interaction_gamma_reward_hyper(
        path=Path(interaction_gamma_reward_hyper_path)
    )
    interaction_gamma_reward_hyper_by_mode = {
        str(k): {
            "alpha_success": _safe_float(v.get("alpha_success")),
            "decay_success": _safe_float(v.get("decay_success")),
            "alpha_failure": _safe_float(v.get("alpha_failure")),
            "decay_failure": _safe_float(v.get("decay_failure")),
            "alpha_drift": _safe_float(v.get("alpha_drift")),
            "decay_drift": _safe_float(v.get("decay_drift")),
            "alpha_violation": _safe_float(v.get("alpha_violation")),
            "decay_violation": _safe_float(v.get("decay_violation")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (interaction_gamma_reward_hyper_state.get("mode", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    interaction_gamma_reward_hyper_by_cause = {
        str(k): {
            "alpha_success": _safe_float(v.get("alpha_success")),
            "decay_success": _safe_float(v.get("decay_success")),
            "alpha_failure": _safe_float(v.get("alpha_failure")),
            "decay_failure": _safe_float(v.get("decay_failure")),
            "alpha_drift": _safe_float(v.get("alpha_drift")),
            "decay_drift": _safe_float(v.get("decay_drift")),
            "alpha_violation": _safe_float(v.get("alpha_violation")),
            "decay_violation": _safe_float(v.get("decay_violation")),
            "count": _safe_float(v.get("count")),
        }
        for k, v in (interaction_gamma_reward_hyper_state.get("cause", {}) or {}).items()
        if isinstance(v, Mapping)
    }
    reward_hyper_timeline_rows: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {
            "alpha_success": [],
            "decay_success": [],
            "alpha_failure": [],
            "decay_failure": [],
            "alpha_drift": [],
            "decay_drift": [],
            "alpha_violation": [],
            "decay_violation": [],
        }
    )
    reward_hyper_pairs = []
    for rec in records:
        vals = {
            "alpha_success": _safe_float(rec.get("reward_alpha_success_used")),
            "decay_success": _safe_float(rec.get("reward_decay_success_used")),
            "alpha_failure": _safe_float(rec.get("reward_alpha_failure_used")),
            "decay_failure": _safe_float(rec.get("reward_decay_failure_used")),
            "alpha_drift": _safe_float(rec.get("reward_alpha_drift_used")),
            "decay_drift": _safe_float(rec.get("reward_decay_drift_used")),
            "alpha_violation": _safe_float(rec.get("reward_alpha_violation_used")),
            "decay_violation": _safe_float(rec.get("reward_decay_violation_used")),
        }
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            for k, v in vals.items():
                if v is not None:
                    reward_hyper_timeline_rows[b][k].append(v)
        if rec.get("success") is not None and vals["alpha_success"] is not None:
            reward_hyper_pairs.append((float(vals["alpha_success"]), 1.0 if bool(rec.get("success")) else 0.0))
    interaction_gamma_reward_hyper_timeline = [
        {
            "bucket": b,
            **{
                f"{k}_avg": (sum(v) / len(v)) if v else None
                for k, v in vals.items()
            },
        }
        for b, vals in sorted(reward_hyper_timeline_rows.items())
    ]
    interaction_gamma_reward_hyper_corr = None
    if len(reward_hyper_pairs) >= 2:
        xs = [x for x, _ in reward_hyper_pairs]
        ys = [y for _, y in reward_hyper_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            interaction_gamma_reward_hyper_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    fusion_values = []
    fusion_by_mode_raw: Dict[str, List[float]] = defaultdict(list)
    fusion_by_cause_raw: Dict[str, List[float]] = defaultdict(list)
    fusion_combo_counts: Dict[str, Dict[str, float]] = defaultdict(lambda: {"count": 0.0, "success": 0.0})
    fusion_timeline_rows: Dict[str, List[float]] = defaultdict(list)
    fusion_pairs = []
    for rec in records:
        fp = _safe_float(rec.get("fusion_prior_used"))
        if fp is None:
            continue
        mode = str(rec.get("fusion_mode_used") or rec.get("strategy_mode") or "unknown")
        cause = str(rec.get("fusion_cause_used") or rec.get("router_dominant_cause") or "unknown")
        terms = str(rec.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        fusion_values.append(fp)
        fusion_by_mode_raw[mode].append(fp)
        fusion_by_cause_raw[cause].append(fp)
        fusion_combo_counts[combo]["count"] += 1.0
        if bool(rec.get("success")):
            fusion_combo_counts[combo]["success"] += 1.0
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if b:
            fusion_timeline_rows[b].append(fp)
        if rec.get("success") is not None:
            fusion_pairs.append((fp, 1.0 if bool(rec.get("success")) else 0.0))
    fusion_by_mode = {k: (sum(v) / len(v)) if v else None for k, v in fusion_by_mode_raw.items()}
    fusion_by_cause = {k: (sum(v) / len(v)) if v else None for k, v in fusion_by_cause_raw.items()}
    fusion_timeline = [
        {"bucket": b, "fusion_prior_avg": (sum(vals) / len(vals)) if vals else None}
        for b, vals in sorted(fusion_timeline_rows.items())
    ]
    fusion_top_combinations = []
    for combo, stat in fusion_combo_counts.items():
        c = float(stat.get("count", 0.0))
        s = float(stat.get("success", 0.0))
        fusion_top_combinations.append(
            {"combo": combo, "count": c, "success": s, "success_rate": (s / c) if c > 0 else 0.0}
        )
    fusion_top_combinations.sort(key=lambda x: (x["success_rate"], x["count"]), reverse=True)
    fusion_success_corr = None
    if len(fusion_pairs) >= 2:
        xs = [x for x, _ in fusion_pairs]
        ys = [y for _, y in fusion_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            fusion_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    # Fusion constellation / path timeline
    fusion_modes = sorted(fusion_by_mode_raw.keys())
    fusion_causes = sorted(fusion_by_cause_raw.keys())
    mode_idx = {m: i for i, m in enumerate(fusion_modes)}
    cause_idx = {c: i for i, c in enumerate(fusion_causes)}
    fusion_constellation_points = []
    for combo, stat in fusion_combo_counts.items():
        parts = combo.split("|", 2)
        m = parts[0] if len(parts) > 0 else "unknown"
        c = parts[1] if len(parts) > 1 else "unknown"
        t = parts[2] if len(parts) > 2 else "none"
        count = float(stat.get("count", 0.0))
        success = float(stat.get("success", 0.0))
        fusion_constellation_points.append(
            {
                "mode": m,
                "cause": c,
                "terms": t,
                "x": mode_idx.get(m, -1),
                "y": cause_idx.get(c, -1),
                "count": count,
                "success_rate": (success / count) if count > 0 else 0.0,
            }
        )
    fusion_constellation_points.sort(
        key=lambda p: (float(p.get("success_rate", 0.0)), float(p.get("count", 0.0))),
        reverse=True,
    )
    fusion_clusters = detect_fusion_clusters(fusion_constellation_points, min_samples=3, eps=0.18)
    bucket_combo_stats: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: {"count": 0.0, "success": 0.0})
    )
    for rec in records:
        fp = _safe_float(rec.get("fusion_prior_used"))
        if fp is None:
            continue
        b = _bucket(str(rec.get("timestamp") or ""), bucket_type)
        if not b:
            continue
        mode = str(rec.get("fusion_mode_used") or rec.get("strategy_mode") or "unknown")
        cause = str(rec.get("fusion_cause_used") or rec.get("router_dominant_cause") or "unknown")
        terms = str(rec.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        bucket_combo_stats[b][combo]["count"] += 1.0
        if bool(rec.get("success")):
            bucket_combo_stats[b][combo]["success"] += 1.0
    fusion_path_timeline = []
    for b in sorted(bucket_combo_stats.keys()):
        best_combo = ""
        best_count = -1.0
        best_success = 0.0
        for combo, st in bucket_combo_stats[b].items():
            c = float(st.get("count", 0.0))
            s = float(st.get("success", 0.0))
            if c > best_count:
                best_combo = combo
                best_count = c
                best_success = s
        fusion_path_timeline.append(
            {
                "bucket": b,
                "top_combo": best_combo,
                "count": best_count if best_count >= 0 else 0.0,
                "success_rate": (best_success / best_count) if best_count > 0 else 0.0,
            }
        )
    fusion_transitions = detect_fusion_transitions(
        fusion_path_timeline,
        min_delta=0.12,
        min_count_jump=4.0,
    ).get("fusion_transitions", [])
    transition_prior_values = [
        _safe_float(r.get("fusion_transition_prior_used"))
        for r in records
        if _safe_float(r.get("fusion_transition_prior_used")) is not None
    ]
    fusion_transition_prior_stats = {
        "count": len(transition_prior_values),
        "avg": (
            (sum(float(v) for v in transition_prior_values) / len(transition_prior_values))
            if transition_prior_values
            else None
        ),
        "max": max(transition_prior_values) if transition_prior_values else None,
    }
    fusion_stability_values = [
        _safe_float(r.get("fusion_stability_index"))
        for r in records
        if _safe_float(r.get("fusion_stability_index")) is not None
    ]
    fusion_stability_stats = {
        "count": len(fusion_stability_values),
        "avg": (
            (sum(float(v) for v in fusion_stability_values) / len(fusion_stability_values))
            if fusion_stability_values
            else None
        ),
        "latest": fusion_stability_values[-1] if fusion_stability_values else None,
    }
    stable_patterns = compute_stable_patterns(
        clusters=fusion_clusters.get("clusters", []),
        transitions=fusion_transitions,
        stability_index=float(fusion_stability_stats.get("latest") or fusion_stability_stats.get("avg") or 0.0),
        success_series=[float(t.get("success_rate") or 0.0) for t in fusion_path_timeline],
        top_n=3,
    ).get("stable_patterns", [])
    stable_pattern_prior_values = [
        _safe_float(r.get("fusion_stable_pattern_prior_used"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_prior_used")) is not None
    ]
    stable_pattern_top_history = [
        {
            "timestamp": str(r.get("timestamp") or ""),
            "top_pattern_id": str(r.get("fusion_stable_pattern_top_id") or ""),
        }
        for r in records[-30:]
        if str(r.get("fusion_stable_pattern_top_id") or "")
    ]
    fusion_stable_pattern_influence = {
        "mean_prior": (
            (sum(float(v) for v in stable_pattern_prior_values) / len(stable_pattern_prior_values))
            if stable_pattern_prior_values
            else None
        ),
        "latest_prior": (stable_pattern_prior_values[-1] if stable_pattern_prior_values else None),
        "top_pattern_history": stable_pattern_top_history,
    }
    stable_pattern_temporal_values = [
        _safe_float(r.get("fusion_stable_pattern_temporal_weight"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_temporal_weight")) is not None
    ]
    stable_pattern_final_prior_values = [
        _safe_float(r.get("fusion_stable_pattern_final_prior"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_final_prior")) is not None
    ]
    stable_pattern_temporal_timeline = [
        {
            "timestamp": str(r.get("timestamp") or ""),
            "temporal_weight": _safe_float(r.get("fusion_stable_pattern_temporal_weight")),
            "final_prior": _safe_float(r.get("fusion_stable_pattern_final_prior")),
            "top_pattern_id": str(r.get("fusion_stable_pattern_top_id") or ""),
        }
        for r in records[-30:]
        if _safe_float(r.get("fusion_stable_pattern_temporal_weight")) is not None
        or _safe_float(r.get("fusion_stable_pattern_final_prior")) is not None
    ]
    fusion_stable_pattern_temporal = {
        "avg_temporal_weight": (
            (sum(float(v) for v in stable_pattern_temporal_values) / len(stable_pattern_temporal_values))
            if stable_pattern_temporal_values
            else None
        ),
        "latest_temporal_weight": (
            stable_pattern_temporal_values[-1] if stable_pattern_temporal_values else None
        ),
        "latest_final_prior": (
            stable_pattern_final_prior_values[-1] if stable_pattern_final_prior_values else None
        ),
        "timeline": stable_pattern_temporal_timeline,
    }
    stable_pattern_drift_values = [
        _safe_float(r.get("fusion_stable_pattern_drift"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_drift")) is not None
    ]
    stable_pattern_forecast_values = [
        _safe_float(r.get("fusion_stable_pattern_forecast"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_forecast")) is not None
    ]
    stable_pattern_forecast_prior_values = [
        _safe_float(r.get("fusion_stable_pattern_forecast_prior_used"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_forecast_prior_used")) is not None
    ]
    stable_pattern_forecast_prior_raw_values = [
        _safe_float(r.get("fusion_stable_pattern_forecast_prior_raw"))
        for r in records
        if _safe_float(r.get("fusion_stable_pattern_forecast_prior_raw")) is not None
    ]
    forecast_stability_values = [
        _safe_float(r.get("fusion_forecast_stability_index"))
        for r in records
        if _safe_float(r.get("fusion_forecast_stability_index")) is not None
    ]
    propagation_bias_values = [
        _safe_float(r.get("fusion_propagation_bias"))
        for r in records
        if _safe_float(r.get("fusion_propagation_bias")) is not None
    ]
    score_after_propagation_values = [
        _safe_float(r.get("fusion_score_after_propagation"))
        for r in records
        if _safe_float(r.get("fusion_score_after_propagation")) is not None
    ]
    mini_policy_bias_values = [
        _safe_float(r.get("fusion_mini_policy_bias"))
        for r in records
        if _safe_float(r.get("fusion_mini_policy_bias")) is not None
    ]
    step_policy_bias_values = [
        _safe_float(r.get("fusion_step_policy_bias"))
        for r in records
        if _safe_float(r.get("fusion_step_policy_bias")) is not None
    ]
    mode_bias_values = [
        _safe_float(r.get("fusion_mode_bias"))
        for r in records
        if _safe_float(r.get("fusion_mode_bias")) is not None
    ]
    score_after_policy_distribution_values = [
        _safe_float(r.get("fusion_score_after_policy_distribution"))
        for r in records
        if _safe_float(r.get("fusion_score_after_policy_distribution")) is not None
    ]
    propagation_temporal_weight_values = [
        _safe_float(r.get("fusion_propagation_temporal_weight"))
        for r in records
        if _safe_float(r.get("fusion_propagation_temporal_weight")) is not None
    ]
    mini_policy_bias_final_values = [
        _safe_float(r.get("fusion_mini_policy_bias_final"))
        for r in records
        if _safe_float(r.get("fusion_mini_policy_bias_final")) is not None
    ]
    step_policy_bias_final_values = [
        _safe_float(r.get("fusion_step_policy_bias_final"))
        for r in records
        if _safe_float(r.get("fusion_step_policy_bias_final")) is not None
    ]
    mode_policy_bias_final_values = [
        _safe_float(r.get("fusion_mode_policy_bias_final"))
        for r in records
        if _safe_float(r.get("fusion_mode_policy_bias_final")) is not None
    ]
    distribution_reward_values = [
        _safe_float(r.get("fusion_distribution_reward"))
        for r in records
        if _safe_float(r.get("fusion_distribution_reward")) is not None
    ]
    distribution_xp_values = [
        _safe_float(r.get("fusion_distribution_xp"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp")) is not None
    ]
    distribution_xp_boost_values = [
        _safe_float(r.get("fusion_distribution_xp_boost"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_boost")) is not None
    ]
    score_after_distribution_xp_values = [
        _safe_float(r.get("fusion_score_after_distribution_xp"))
        for r in records
        if _safe_float(r.get("fusion_score_after_distribution_xp")) is not None
    ]
    distribution_xp_alpha_values = [
        _safe_float(r.get("fusion_distribution_xp_alpha"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_alpha")) is not None
    ]
    distribution_xp_decay_values = [
        _safe_float(r.get("fusion_distribution_xp_decay"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_decay")) is not None
    ]
    distribution_xp_alpha_gated_values = [
        _safe_float(r.get("fusion_distribution_xp_alpha_gated"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_alpha_gated")) is not None
    ]
    distribution_xp_decay_gated_values = [
        _safe_float(r.get("fusion_distribution_xp_decay_gated"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_decay_gated")) is not None
    ]
    distribution_xp_boost_gated_values = [
        _safe_float(r.get("fusion_distribution_xp_boost_gated"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_boost_gated")) is not None
    ]
    distribution_xp_adapted_values = [
        _safe_float(r.get("fusion_distribution_xp_adapted"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_adapted")) is not None
    ]
    xp_stability_index_values = [
        _safe_float(r.get("fusion_xp_stability_index"))
        for r in records
        if _safe_float(r.get("fusion_xp_stability_index")) is not None
    ]
    score_after_xp_stability_gate_values = [
        _safe_float(r.get("fusion_score_after_xp_stability_gate"))
        for r in records
        if _safe_float(r.get("fusion_score_after_xp_stability_gate")) is not None
    ]
    distribution_xp_alpha_regime_values = [
        _safe_float(r.get("fusion_distribution_xp_alpha_regime"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_alpha_regime")) is not None
    ]
    distribution_xp_decay_regime_values = [
        _safe_float(r.get("fusion_distribution_xp_decay_regime"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_decay_regime")) is not None
    ]
    distribution_xp_boost_regime_values = [
        _safe_float(r.get("fusion_distribution_xp_boost_regime"))
        for r in records
        if _safe_float(r.get("fusion_distribution_xp_boost_regime")) is not None
    ]
    score_after_xp_regime_values = [
        _safe_float(r.get("fusion_score_after_xp_regime"))
        for r in records
        if _safe_float(r.get("fusion_score_after_xp_regime")) is not None
    ]
    xp_regime_counts: Dict[str, int] = defaultdict(int)
    for r in records:
        rg = str(r.get("fusion_xp_regime") or "").strip()
        if rg:
            xp_regime_counts[rg] += 1
    score_after_distribution_xp_adapted_values = [
        _safe_float(r.get("fusion_score_after_distribution_xp_adapted"))
        for r in records
        if _safe_float(r.get("fusion_score_after_distribution_xp_adapted")) is not None
    ]
    global_stability_values = [
        _safe_float(r.get("fusion_global_stability"))
        for r in records
        if _safe_float(r.get("fusion_global_stability")) is not None
    ]
    global_stability_classes: Dict[str, int] = defaultdict(int)
    for r in records:
        cls = str(r.get("fusion_global_stability_class") or "")
        if cls:
            global_stability_classes[cls] += 1
    latest_global_class = ""
    for r in reversed(records):
        cls = str(r.get("fusion_global_stability_class") or "")
        if cls:
            latest_global_class = cls
            break
    fusion_stability_components = {
        "fusion": (
            sum(float(_safe_float(r.get("fusion_stability_index")) or 0.0) for r in records)
            / max(1, len([r for r in records if _safe_float(r.get("fusion_stability_index")) is not None]))
            if any(_safe_float(r.get("fusion_stability_index")) is not None for r in records)
            else None
        ),
        "temporal": (
            sum(float(_safe_float(r.get("fusion_stable_pattern_temporal_weight")) or 0.0) for r in records)
            / max(1, len([r for r in records if _safe_float(r.get("fusion_stable_pattern_temporal_weight")) is not None]))
            if any(_safe_float(r.get("fusion_stable_pattern_temporal_weight")) is not None for r in records)
            else None
        ),
        "drift_inverse": (
            sum(1.0 - min(1.0, abs(float(_safe_float(r.get("fusion_stable_pattern_drift")) or 0.0))) for r in records)
            / max(1, len([r for r in records if _safe_float(r.get("fusion_stable_pattern_drift")) is not None]))
            if any(_safe_float(r.get("fusion_stable_pattern_drift")) is not None for r in records)
            else None
        ),
        "forecast": (
            sum(float(_safe_float(r.get("fusion_forecast_stability_index")) or 0.0) for r in records)
            / max(1, len([r for r in records if _safe_float(r.get("fusion_forecast_stability_index")) is not None]))
            if any(_safe_float(r.get("fusion_forecast_stability_index")) is not None for r in records)
            else None
        ),
    }
    forecast_pairs = []
    for r in records:
        x = _safe_float(r.get("fusion_stable_pattern_forecast_prior_used"))
        s = r.get("success")
        if x is None or s is None:
            continue
        forecast_pairs.append((float(x), 1.0 if bool(s) else 0.0))
    forecast_success_corr = None
    if len(forecast_pairs) >= 2:
        xs = [x for x, _ in forecast_pairs]
        ys = [y for _, y in forecast_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            forecast_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    fusion_stable_pattern_forecast = {
        "latest_drift": (stable_pattern_drift_values[-1] if stable_pattern_drift_values else None),
        "drift_avg": (
            (sum(float(v) for v in stable_pattern_drift_values) / len(stable_pattern_drift_values))
            if stable_pattern_drift_values
            else None
        ),
        "predicted_stability": (
            (sum(float(v) for v in stable_pattern_forecast_values) / len(stable_pattern_forecast_values))
            if stable_pattern_forecast_values
            else None
        ),
        "latest_forecast": (
            stable_pattern_forecast_values[-1] if stable_pattern_forecast_values else None
        ),
        "avg_forecast_prior": (
            (sum(float(v) for v in stable_pattern_forecast_prior_values) / len(stable_pattern_forecast_prior_values))
            if stable_pattern_forecast_prior_values
            else None
        ),
        "avg_forecast_prior_raw": (
            (
                sum(float(v) for v in stable_pattern_forecast_prior_raw_values)
                / len(stable_pattern_forecast_prior_raw_values)
            )
            if stable_pattern_forecast_prior_raw_values
            else None
        ),
        "latest_forecast_prior": (
            stable_pattern_forecast_prior_values[-1] if stable_pattern_forecast_prior_values else None
        ),
        "latest_forecast_prior_raw": (
            stable_pattern_forecast_prior_raw_values[-1]
            if stable_pattern_forecast_prior_raw_values
            else None
        ),
        "avg_forecast_stability": (
            (sum(float(v) for v in forecast_stability_values) / len(forecast_stability_values))
            if forecast_stability_values
            else None
        ),
        "latest_forecast_stability": (
            forecast_stability_values[-1] if forecast_stability_values else None
        ),
        "forecast_volatility": (
            (max(float(v) for v in forecast_stability_values) - min(float(v) for v in forecast_stability_values))
            if forecast_stability_values
            else None
        ),
        "damping_avg": (
            (
                (sum(float(v) for v in stable_pattern_forecast_prior_raw_values) / len(stable_pattern_forecast_prior_raw_values))
                - (sum(float(v) for v in stable_pattern_forecast_prior_values) / len(stable_pattern_forecast_prior_values))
            )
            if stable_pattern_forecast_prior_values and stable_pattern_forecast_prior_raw_values
            else None
        ),
        "forecast_success_corr": forecast_success_corr,
    }
    fusion_global_stability = {
        "avg": (
            (sum(float(v) for v in global_stability_values) / len(global_stability_values))
            if global_stability_values
            else None
        ),
        "latest": (global_stability_values[-1] if global_stability_values else None),
        "class_distribution": dict(global_stability_classes),
        "latest_class": latest_global_class,
        "components": fusion_stability_components,
    }
    propagation_pairs = []
    for r in records:
        x = _safe_float(r.get("fusion_propagation_bias"))
        s = r.get("success")
        if x is None or s is None:
            continue
        propagation_pairs.append((float(x), 1.0 if bool(s) else 0.0))
    propagation_success_corr = None
    if len(propagation_pairs) >= 2:
        xs = [x for x, _ in propagation_pairs]
        ys = [y for _, y in propagation_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            propagation_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    fusion_propagation = {
        "avg_propagation_bias": (
            (sum(float(v) for v in propagation_bias_values) / len(propagation_bias_values))
            if propagation_bias_values
            else None
        ),
        "latest_propagation_bias": (
            propagation_bias_values[-1] if propagation_bias_values else None
        ),
        "avg_score_after_propagation": (
            (
                sum(float(v) for v in score_after_propagation_values)
                / len(score_after_propagation_values)
            )
            if score_after_propagation_values
            else None
        ),
        "latest_score_after_propagation": (
            score_after_propagation_values[-1] if score_after_propagation_values else None
        ),
        "bias_success_corr": propagation_success_corr,
    }
    distribution_pairs = []
    for r in records:
        x = _safe_float(r.get("fusion_mini_policy_bias"))
        s = r.get("success")
        if x is None or s is None:
            continue
        distribution_pairs.append((float(x), 1.0 if bool(s) else 0.0))
    distribution_success_corr = None
    if len(distribution_pairs) >= 2:
        xs = [x for x, _ in distribution_pairs]
        ys = [y for _, y in distribution_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            distribution_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    fusion_propagation_distribution = {
        "avg_mini_policy_bias": (
            (sum(float(v) for v in mini_policy_bias_values) / len(mini_policy_bias_values))
            if mini_policy_bias_values
            else None
        ),
        "latest_mini_policy_bias": (
            mini_policy_bias_values[-1] if mini_policy_bias_values else None
        ),
        "avg_step_policy_bias": (
            (sum(float(v) for v in step_policy_bias_values) / len(step_policy_bias_values))
            if step_policy_bias_values
            else None
        ),
        "latest_step_policy_bias": (
            step_policy_bias_values[-1] if step_policy_bias_values else None
        ),
        "avg_mode_bias": (
            (sum(float(v) for v in mode_bias_values) / len(mode_bias_values))
            if mode_bias_values
            else None
        ),
        "latest_mode_bias": (
            mode_bias_values[-1] if mode_bias_values else None
        ),
        "avg_score_after_policy_distribution": (
            (
                sum(float(v) for v in score_after_policy_distribution_values)
                / len(score_after_policy_distribution_values)
            )
            if score_after_policy_distribution_values
            else None
        ),
        "latest_score_after_policy_distribution": (
            score_after_policy_distribution_values[-1]
            if score_after_policy_distribution_values
            else None
        ),
        "distribution_success_corr": distribution_success_corr,
    }
    fusion_propagation_temporal = {
        "temporal_weight_avg": (
            (
                sum(float(v) for v in propagation_temporal_weight_values)
                / len(propagation_temporal_weight_values)
            )
            if propagation_temporal_weight_values
            else None
        ),
        "temporal_weight_latest": (
            propagation_temporal_weight_values[-1]
            if propagation_temporal_weight_values
            else None
        ),
        "avg_mini_policy_bias_final": (
            (sum(float(v) for v in mini_policy_bias_final_values) / len(mini_policy_bias_final_values))
            if mini_policy_bias_final_values
            else None
        ),
        "avg_step_policy_bias_final": (
            (sum(float(v) for v in step_policy_bias_final_values) / len(step_policy_bias_final_values))
            if step_policy_bias_final_values
            else None
        ),
        "avg_mode_policy_bias_final": (
            (sum(float(v) for v in mode_policy_bias_final_values) / len(mode_policy_bias_final_values))
            if mode_policy_bias_final_values
            else None
        ),
        "latest_score_after_policy_distribution": (
            score_after_policy_distribution_values[-1]
            if score_after_policy_distribution_values
            else None
        ),
    }
    xp_pairs = []
    for r in records:
        x = _safe_float(r.get("fusion_distribution_xp_boost"))
        s = r.get("success")
        if x is None or s is None:
            continue
        xp_pairs.append((float(x), 1.0 if bool(s) else 0.0))
    xp_success_corr = None
    if len(xp_pairs) >= 2:
        xs = [x for x, _ in xp_pairs]
        ys = [y for _, y in xp_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            xp_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    fusion_propagation_xp = {
        "avg_distribution_reward": (
            (sum(float(v) for v in distribution_reward_values) / len(distribution_reward_values))
            if distribution_reward_values
            else None
        ),
        "avg_distribution_xp": (
            (sum(float(v) for v in distribution_xp_values) / len(distribution_xp_values))
            if distribution_xp_values
            else None
        ),
        "latest_distribution_xp": (
            distribution_xp_values[-1] if distribution_xp_values else None
        ),
        "avg_distribution_xp_boost": (
            (sum(float(v) for v in distribution_xp_boost_values) / len(distribution_xp_boost_values))
            if distribution_xp_boost_values
            else None
        ),
        "latest_distribution_xp_boost": (
            distribution_xp_boost_values[-1] if distribution_xp_boost_values else None
        ),
        "avg_distribution_xp_alpha": (
            (sum(float(v) for v in distribution_xp_alpha_values) / len(distribution_xp_alpha_values))
            if distribution_xp_alpha_values
            else None
        ),
        "latest_distribution_xp_alpha": (
            distribution_xp_alpha_values[-1] if distribution_xp_alpha_values else None
        ),
        "avg_distribution_xp_decay": (
            (sum(float(v) for v in distribution_xp_decay_values) / len(distribution_xp_decay_values))
            if distribution_xp_decay_values
            else None
        ),
        "latest_distribution_xp_decay": (
            distribution_xp_decay_values[-1] if distribution_xp_decay_values else None
        ),
        "avg_distribution_xp_alpha_gated": (
            (sum(float(v) for v in distribution_xp_alpha_gated_values) / len(distribution_xp_alpha_gated_values))
            if distribution_xp_alpha_gated_values
            else None
        ),
        "latest_distribution_xp_alpha_gated": (
            distribution_xp_alpha_gated_values[-1] if distribution_xp_alpha_gated_values else None
        ),
        "avg_distribution_xp_decay_gated": (
            (sum(float(v) for v in distribution_xp_decay_gated_values) / len(distribution_xp_decay_gated_values))
            if distribution_xp_decay_gated_values
            else None
        ),
        "latest_distribution_xp_decay_gated": (
            distribution_xp_decay_gated_values[-1] if distribution_xp_decay_gated_values else None
        ),
        "avg_distribution_xp_boost_gated": (
            (sum(float(v) for v in distribution_xp_boost_gated_values) / len(distribution_xp_boost_gated_values))
            if distribution_xp_boost_gated_values
            else None
        ),
        "latest_distribution_xp_boost_gated": (
            distribution_xp_boost_gated_values[-1] if distribution_xp_boost_gated_values else None
        ),
        "avg_distribution_xp_adapted": (
            (sum(float(v) for v in distribution_xp_adapted_values) / len(distribution_xp_adapted_values))
            if distribution_xp_adapted_values
            else None
        ),
        "latest_distribution_xp_adapted": (
            distribution_xp_adapted_values[-1] if distribution_xp_adapted_values else None
        ),
        "avg_score_after_distribution_xp": (
            (
                sum(float(v) for v in score_after_distribution_xp_values)
                / len(score_after_distribution_xp_values)
            )
            if score_after_distribution_xp_values
            else None
        ),
        "latest_score_after_distribution_xp": (
            score_after_distribution_xp_values[-1]
            if score_after_distribution_xp_values
            else None
        ),
        "avg_score_after_distribution_xp_adapted": (
            (
                sum(float(v) for v in score_after_distribution_xp_adapted_values)
                / len(score_after_distribution_xp_adapted_values)
            )
            if score_after_distribution_xp_adapted_values
            else None
        ),
        "latest_score_after_distribution_xp_adapted": (
            score_after_distribution_xp_adapted_values[-1]
            if score_after_distribution_xp_adapted_values
            else None
        ),
        "avg_xp_stability_index": (
            (sum(float(v) for v in xp_stability_index_values) / len(xp_stability_index_values))
            if xp_stability_index_values
            else None
        ),
        "latest_xp_stability_index": (
            xp_stability_index_values[-1] if xp_stability_index_values else None
        ),
        "avg_score_after_xp_stability_gate": (
            (
                sum(float(v) for v in score_after_xp_stability_gate_values)
                / len(score_after_xp_stability_gate_values)
            )
            if score_after_xp_stability_gate_values
            else None
        ),
        "latest_score_after_xp_stability_gate": (
            score_after_xp_stability_gate_values[-1]
            if score_after_xp_stability_gate_values
            else None
        ),
        "avg_distribution_xp_alpha_regime": (
            (sum(float(v) for v in distribution_xp_alpha_regime_values) / len(distribution_xp_alpha_regime_values))
            if distribution_xp_alpha_regime_values
            else None
        ),
        "latest_distribution_xp_alpha_regime": (
            distribution_xp_alpha_regime_values[-1] if distribution_xp_alpha_regime_values else None
        ),
        "avg_distribution_xp_decay_regime": (
            (sum(float(v) for v in distribution_xp_decay_regime_values) / len(distribution_xp_decay_regime_values))
            if distribution_xp_decay_regime_values
            else None
        ),
        "latest_distribution_xp_decay_regime": (
            distribution_xp_decay_regime_values[-1] if distribution_xp_decay_regime_values else None
        ),
        "avg_distribution_xp_boost_regime": (
            (sum(float(v) for v in distribution_xp_boost_regime_values) / len(distribution_xp_boost_regime_values))
            if distribution_xp_boost_regime_values
            else None
        ),
        "latest_distribution_xp_boost_regime": (
            distribution_xp_boost_regime_values[-1] if distribution_xp_boost_regime_values else None
        ),
        "avg_score_after_xp_regime": (
            (
                sum(float(v) for v in score_after_xp_regime_values)
                / len(score_after_xp_regime_values)
            )
            if score_after_xp_regime_values
            else None
        ),
        "latest_score_after_xp_regime": (
            score_after_xp_regime_values[-1] if score_after_xp_regime_values else None
        ),
        "xp_regime_count": dict(xp_regime_counts),
        "latest_xp_regime": (
            next((str(r.get("fusion_xp_regime")) for r in reversed(records) if str(r.get("fusion_xp_regime") or "")), "")
            if records
            else ""
        ),
        "xp_boost_success_corr": xp_success_corr,
    }
    meta_policy_vectors: List[List[float]] = []
    meta_policy_regime_counts: Dict[str, int] = defaultdict(int)
    meta_policy_drift_values: List[float] = []
    meta_policy_drift_avg_values: List[float] = []
    meta_policy_drift_accel_values: List[float] = []
    meta_policy_stability_scores: List[float] = []
    meta_policy_regime2_counts: Dict[str, int] = defaultdict(int)
    prev_vec: List[float] | None = None
    for rec in records:
        vec_raw = rec.get("meta_policy_vector")
        if isinstance(vec_raw, list) and vec_raw:
            vec = [float(v) for v in vec_raw if _safe_float(v) is not None]
            if vec:
                meta_policy_vectors.append(vec)
                if prev_vec is not None:
                    d = min(len(prev_vec), len(vec))
                    diff = [vec[i] - prev_vec[i] for i in range(d)]
                    meta_policy_drift_values.append((sum(x * x for x in diff) ** 0.5))
                prev_vec = vec
        rg = str(rec.get("meta_policy_regime_tag") or rec.get("fusion_xp_regime") or "").strip()
        if rg:
            meta_policy_regime_counts[rg] += 1
        drift_obj = rec.get("meta_policy_drift")
        if isinstance(drift_obj, Mapping):
            d_avg = _safe_float(drift_obj.get("avg_drift"))
            d_acc = _safe_float(drift_obj.get("drift_accel"))
            if d_avg is not None:
                meta_policy_drift_avg_values.append(float(d_avg))
            if d_acc is not None:
                meta_policy_drift_accel_values.append(float(d_acc))
        s2 = _safe_float(rec.get("meta_policy_stability_score"))
        if s2 is not None:
            meta_policy_stability_scores.append(float(s2))
        rg2 = str(rec.get("meta_policy_regime") or "").strip()
        if rg2:
            meta_policy_regime2_counts[rg2] += 1
    latest_meta_vec = meta_policy_vectors[-1] if meta_policy_vectors else []
    meta_policy_fingerprint = {
        "vector_dim": len(latest_meta_vec),
        "latest_vector": latest_meta_vec,
        "drift_avg": (
            (sum(meta_policy_drift_values) / len(meta_policy_drift_values))
            if meta_policy_drift_values
            else None
        ),
        "drift_latest": (meta_policy_drift_values[-1] if meta_policy_drift_values else None),
        "regime_counts": dict(meta_policy_regime_counts),
        "regime_timeline": [
            {
                "timestamp": str(r.get("timestamp") or ""),
                "regime": str(r.get("meta_policy_regime_tag") or r.get("fusion_xp_regime") or ""),
            }
            for r in records[-40:]
            if str(r.get("meta_policy_regime_tag") or r.get("fusion_xp_regime") or "")
        ],
    }
    meta_policy_drift = {
        "avg_drift": (
            (sum(meta_policy_drift_avg_values) / len(meta_policy_drift_avg_values))
            if meta_policy_drift_avg_values
            else None
        ),
        "latest_drift": (meta_policy_drift_avg_values[-1] if meta_policy_drift_avg_values else None),
        "avg_accel": (
            (sum(meta_policy_drift_accel_values) / len(meta_policy_drift_accel_values))
            if meta_policy_drift_accel_values
            else None
        ),
        "latest_accel": (
            meta_policy_drift_accel_values[-1] if meta_policy_drift_accel_values else None
        ),
        "avg_stability_score": (
            (sum(meta_policy_stability_scores) / len(meta_policy_stability_scores))
            if meta_policy_stability_scores
            else None
        ),
        "latest_stability_score": (
            meta_policy_stability_scores[-1] if meta_policy_stability_scores else None
        ),
        "regime_histogram": dict(meta_policy_regime2_counts),
        "timeline": [
            {
                "timestamp": str(r.get("timestamp") or ""),
                "avg_drift": (
                    _safe_float((r.get("meta_policy_drift") or {}).get("avg_drift"))
                    if isinstance(r.get("meta_policy_drift"), Mapping)
                    else None
                ),
                "drift_accel": (
                    _safe_float((r.get("meta_policy_drift") or {}).get("drift_accel"))
                    if isinstance(r.get("meta_policy_drift"), Mapping)
                    else None
                ),
                "stability_score": _safe_float(r.get("meta_policy_stability_score")),
                "regime": str(r.get("meta_policy_regime") or ""),
            }
            for r in records[-40:]
        ],
    }
    transition_type_counts: Dict[str, int] = defaultdict(int)
    transition_points: List[Mapping[str, Any]] = []
    phase_histogram: Dict[str, int] = defaultdict(int)
    transition_rates: List[float] = []
    transition_strengths: List[float] = []
    phase_seq: List[str] = []
    for rec in records:
        tr = rec.get("meta_policy_transitions")
        if isinstance(tr, Mapping):
            pts = tr.get("transition_points")
            if isinstance(pts, list):
                for p in pts:
                    if not isinstance(p, Mapping):
                        continue
                    transition_points.append(p)
                    reasons = p.get("reasons")
                    if isinstance(reasons, list):
                        for rs in reasons:
                            if isinstance(rs, Mapping):
                                k = str(rs.get("type") or "")
                                if k:
                                    transition_type_counts[k] += 1
        phase = str(rec.get("meta_policy_phase") or "").strip()
        if phase:
            phase_histogram[phase] += 1
            phase_seq.append(phase)
        ti = rec.get("meta_policy_transition_intensity")
        if isinstance(ti, Mapping):
            rt = _safe_float(ti.get("transition_rate"))
            st = _safe_float(ti.get("avg_transition_strength"))
            if rt is not None:
                transition_rates.append(float(rt))
            if st is not None:
                transition_strengths.append(float(st))
    phase_transition_matrix: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    if len(phase_seq) >= 2:
        for i in range(1, len(phase_seq)):
            phase_transition_matrix[phase_seq[i - 1]][phase_seq[i]] += 1
    meta_policy_transition = {
        "total_transition_points": len(transition_points),
        "transition_type_frequency": dict(transition_type_counts),
        "latest_phase": phase_seq[-1] if phase_seq else "",
        "phase_histogram": dict(phase_histogram),
        "phase_transition_matrix": {k: dict(v) for k, v in phase_transition_matrix.items()},
        "transition_rate_avg": (
            (sum(transition_rates) / len(transition_rates)) if transition_rates else None
        ),
        "avg_transition_strength": (
            (sum(transition_strengths) / len(transition_strengths)) if transition_strengths else None
        ),
        "timeline": [
            {
                "timestamp": str(r.get("timestamp") or ""),
                "phase": str(r.get("meta_policy_phase") or ""),
                "transition_rate": (
                    _safe_float((r.get("meta_policy_transition_intensity") or {}).get("transition_rate"))
                    if isinstance(r.get("meta_policy_transition_intensity"), Mapping)
                    else None
                ),
                "avg_transition_strength": (
                    _safe_float((r.get("meta_policy_transition_intensity") or {}).get("avg_transition_strength"))
                    if isinstance(r.get("meta_policy_transition_intensity"), Mapping)
                    else None
                ),
            }
            for r in records[-40:]
        ],
    }
    mp_forecast_probs: List[float] = []
    mp_forecast_horizons: List[float] = []
    mp_forecast_scores: List[float] = []
    mp_stability_index_vals: List[float] = []
    mp_forecast_type_counts: Dict[str, int] = defaultdict(int)
    mp_driver_counts: Dict[str, int] = defaultdict(int)
    mp_forecast_timeline: List[Dict[str, Any]] = []
    for rec in records:
        p = _safe_float(rec.get("meta_policy_forecast_next_transition_prob"))
        h = _safe_float(rec.get("meta_policy_forecast_horizon"))
        s = _safe_float(rec.get("meta_policy_global_forecast_score"))
        si = _safe_float(rec.get("meta_policy_stability_index"))
        typ = str(rec.get("meta_policy_forecast_type") or "").strip()
        drv = str(rec.get("meta_policy_global_forecast_driver") or "").strip()
        if p is not None:
            mp_forecast_probs.append(float(p))
        if h is not None:
            mp_forecast_horizons.append(float(h))
        if s is not None:
            mp_forecast_scores.append(float(s))
        if si is not None:
            mp_stability_index_vals.append(float(si))
        if typ:
            mp_forecast_type_counts[typ] += 1
        if drv:
            mp_driver_counts[drv] += 1
        mp_forecast_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "stability_index": si,
                "next_transition_prob": p,
                "forecast_type": typ,
                "forecast_horizon": h,
                "global_forecast_score": s,
            }
        )
    mp_success_pairs = []
    for rec in records:
        s = _safe_float(rec.get("meta_policy_global_forecast_score"))
        if s is None or rec.get("success") is None:
            continue
        mp_success_pairs.append((float(s), 1.0 if bool(rec.get("success")) else 0.0))
    mp_forecast_success_corr = None
    if len(mp_success_pairs) >= 2:
        xs = [x for x, _ in mp_success_pairs]
        ys = [y for _, y in mp_success_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mp_forecast_success_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_forecast = {
        "avg_stability_index": (
            (sum(mp_stability_index_vals) / len(mp_stability_index_vals))
            if mp_stability_index_vals
            else None
        ),
        "latest_stability_index": (mp_stability_index_vals[-1] if mp_stability_index_vals else None),
        "avg_next_transition_prob": (
            (sum(mp_forecast_probs) / len(mp_forecast_probs)) if mp_forecast_probs else None
        ),
        "latest_next_transition_prob": (
            mp_forecast_probs[-1] if mp_forecast_probs else None
        ),
        "avg_forecast_horizon": (
            (sum(mp_forecast_horizons) / len(mp_forecast_horizons))
            if mp_forecast_horizons
            else None
        ),
        "latest_forecast_horizon": (
            mp_forecast_horizons[-1] if mp_forecast_horizons else None
        ),
        "avg_global_forecast_score": (
            (sum(mp_forecast_scores) / len(mp_forecast_scores))
            if mp_forecast_scores
            else None
        ),
        "latest_global_forecast_score": (
            mp_forecast_scores[-1] if mp_forecast_scores else None
        ),
        "forecast_type_distribution": dict(mp_forecast_type_counts),
        "driver_distribution": dict(mp_driver_counts),
        "forecast_success_corr": mp_forecast_success_corr,
        "timeline": mp_forecast_timeline[-40:],
    }
    mpi_raw_vals: List[float] = []
    mpi_scale_vals: List[float] = []
    mpi_score_vals: List[float] = []
    mpi_score_after_vals: List[float] = []
    mpi_mini_vals: List[float] = []
    mpi_step_vals: List[float] = []
    mpi_mode_vals: List[float] = []
    mpi_success_pairs: List[tuple[float, float]] = []
    mpi_timeline: List[Dict[str, Any]] = []
    for rec in records:
        rv = _safe_float(rec.get("meta_policy_influence_raw"))
        sv = _safe_float(rec.get("meta_policy_influence_scale"))
        iv = _safe_float(rec.get("meta_policy_influence_score"))
        av = _safe_float(rec.get("score_after_meta_policy_influence"))
        dist = rec.get("meta_policy_influence_distribution")
        dm = ds = dmd = None
        if isinstance(dist, Mapping):
            dm = _safe_float(dist.get("mini_policy_bias"))
            ds = _safe_float(dist.get("step_policy_bias"))
            dmd = _safe_float(dist.get("mode_bias"))
        if rv is not None:
            mpi_raw_vals.append(float(rv))
        if sv is not None:
            mpi_scale_vals.append(float(sv))
        if iv is not None:
            mpi_score_vals.append(float(iv))
            if rec.get("success") is not None:
                mpi_success_pairs.append((float(iv), 1.0 if bool(rec.get("success")) else 0.0))
        if av is not None:
            mpi_score_after_vals.append(float(av))
        if dm is not None:
            mpi_mini_vals.append(float(dm))
        if ds is not None:
            mpi_step_vals.append(float(ds))
        if dmd is not None:
            mpi_mode_vals.append(float(dmd))
        mpi_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "raw": rv,
                "scale": sv,
                "score": iv,
                "score_after": av,
                "mini_policy_bias": dm,
                "step_policy_bias": ds,
                "mode_bias": dmd,
            }
        )
    mpi_corr = None
    if len(mpi_success_pairs) >= 2:
        xs = [x for x, _ in mpi_success_pairs]
        ys = [y for _, y in mpi_success_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpi_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_influence = {
        "influence_raw_avg": (sum(mpi_raw_vals) / len(mpi_raw_vals)) if mpi_raw_vals else None,
        "influence_scale_avg": (sum(mpi_scale_vals) / len(mpi_scale_vals)) if mpi_scale_vals else None,
        "influence_avg": (sum(mpi_score_vals) / len(mpi_score_vals)) if mpi_score_vals else None,
        "influence_latest": (mpi_score_vals[-1] if mpi_score_vals else None),
        "score_after_influence_avg": (
            (sum(mpi_score_after_vals) / len(mpi_score_after_vals)) if mpi_score_after_vals else None
        ),
        "score_after_influence_latest": (
            mpi_score_after_vals[-1] if mpi_score_after_vals else None
        ),
        "distribution_avg": {
            "mini_policy_bias": (sum(mpi_mini_vals) / len(mpi_mini_vals)) if mpi_mini_vals else None,
            "step_policy_bias": (sum(mpi_step_vals) / len(mpi_step_vals)) if mpi_step_vals else None,
            "mode_bias": (sum(mpi_mode_vals) / len(mpi_mode_vals)) if mpi_mode_vals else None,
        },
        "influence_success_corr": mpi_corr,
        "timeline": mpi_timeline[-40:],
    }
    mpc_raw_vals: List[float] = []
    mpc_gated_vals: List[float] = []
    mpc_alpha_vals: List[float] = []
    mpc_decay_vals: List[float] = []
    mpc_boost_vals: List[float] = []
    mpc_score_vals: List[float] = []
    mpc_pairs: List[tuple[float, float]] = []
    mpc_timeline: List[Dict[str, Any]] = []
    for rec in records:
        rv = _safe_float(rec.get("meta_policy_cross_xp_influence_raw"))
        gv = _safe_float(rec.get("meta_policy_cross_xp_influence_gated"))
        av = _safe_float(rec.get("xp_alpha_after_meta_policy"))
        dv = _safe_float(rec.get("xp_decay_after_meta_policy"))
        bv = _safe_float(rec.get("xp_boost_after_meta_policy"))
        sv = _safe_float(rec.get("score_after_meta_policy_cross_xp"))
        if rv is not None:
            mpc_raw_vals.append(float(rv))
        if gv is not None:
            mpc_gated_vals.append(float(gv))
            if rec.get("success") is not None:
                mpc_pairs.append((float(gv), 1.0 if bool(rec.get("success")) else 0.0))
        if av is not None:
            mpc_alpha_vals.append(float(av))
        if dv is not None:
            mpc_decay_vals.append(float(dv))
        if bv is not None:
            mpc_boost_vals.append(float(bv))
        if sv is not None:
            mpc_score_vals.append(float(sv))
        mpc_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "raw": rv,
                "gated": gv,
                "xp_alpha": av,
                "xp_decay": dv,
                "xp_boost": bv,
                "score_after_cross": sv,
            }
        )
    mpc_corr = None
    if len(mpc_pairs) >= 2:
        xs = [x for x, _ in mpc_pairs]
        ys = [y for _, y in mpc_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpc_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_cross_influence = {
        "raw_avg": (sum(mpc_raw_vals) / len(mpc_raw_vals)) if mpc_raw_vals else None,
        "gated_avg": (sum(mpc_gated_vals) / len(mpc_gated_vals)) if mpc_gated_vals else None,
        "gated_latest": (mpc_gated_vals[-1] if mpc_gated_vals else None),
        "xp_alpha_avg": (sum(mpc_alpha_vals) / len(mpc_alpha_vals)) if mpc_alpha_vals else None,
        "xp_decay_avg": (sum(mpc_decay_vals) / len(mpc_decay_vals)) if mpc_decay_vals else None,
        "xp_boost_avg": (sum(mpc_boost_vals) / len(mpc_boost_vals)) if mpc_boost_vals else None,
        "score_after_cross_avg": (sum(mpc_score_vals) / len(mpc_score_vals)) if mpc_score_vals else None,
        "cross_success_corr": mpc_corr,
        "timeline": mpc_timeline[-40:],
    }
    mpm_bias_vals: List[float] = []
    mpm_bias_v09_vals: List[float] = []
    mpm_bias_coherence_vals: List[float] = []
    mpm_bias_self_audit_vals: List[float] = []
    mpm_score_vals: List[float] = []
    mpm_score_v09_vals: List[float] = []
    mpm_mode_counts: Dict[str, int] = defaultdict(int)
    mpm_mode_v09_counts: Dict[str, int] = defaultdict(int)
    mpm_coherence_states: Dict[str, int] = defaultdict(int)
    mpm_self_audit_states: Dict[str, int] = defaultdict(int)
    mpm_pairs: List[tuple[float, float]] = []
    mpm_v09_pairs: List[tuple[float, float]] = []
    mpm_timeline: List[Dict[str, Any]] = []
    for rec in records:
        b = _safe_float(rec.get("meta_policy_mode_bias"))
        b9 = _safe_float(rec.get("meta_policy_mode_bias_v0_9"))
        bc = _safe_float(rec.get("meta_policy_mode_bias_coherence"))
        ba = _safe_float(rec.get("meta_policy_mode_bias_self_audit"))
        s = _safe_float(rec.get("score_after_meta_policy_mode"))
        s9 = _safe_float(rec.get("score_after_meta_policy_v0_9"))
        m = str(rec.get("mode_after_meta_policy") or "").strip()
        m9 = str(rec.get("mode_after_meta_policy_v0_9") or "").strip()
        cs = str(rec.get("meta_policy_coherence_state") or "").strip()
        as_ = str(rec.get("meta_policy_self_audit_state") or "").strip()
        if b is not None:
            mpm_bias_vals.append(float(b))
            if rec.get("success") is not None:
                mpm_pairs.append((float(b), 1.0 if bool(rec.get("success")) else 0.0))
        if b9 is not None:
            mpm_bias_v09_vals.append(float(b9))
            if rec.get("success") is not None:
                mpm_v09_pairs.append((float(b9), 1.0 if bool(rec.get("success")) else 0.0))
        if bc is not None:
            mpm_bias_coherence_vals.append(float(bc))
        if ba is not None:
            mpm_bias_self_audit_vals.append(float(ba))
        if s is not None:
            mpm_score_vals.append(float(s))
        if s9 is not None:
            mpm_score_v09_vals.append(float(s9))
        if m:
            mpm_mode_counts[m] += 1
        if m9:
            mpm_mode_v09_counts[m9] += 1
        if cs:
            mpm_coherence_states[cs] += 1
        if as_:
            mpm_self_audit_states[as_] += 1
        mpm_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "mode_bias": b,
                "mode_after": m,
                "score_after_mode": s,
                "mode_bias_v0_9": b9,
                "mode_after_v0_9": m9,
                "score_after_mode_v0_9": s9,
                "mode_bias_coherence": bc,
                "mode_bias_self_audit": ba,
                "coherence_state": cs,
                "self_audit_state": as_,
            }
        )
    mpm_corr = None
    if len(mpm_pairs) >= 2:
        xs = [x for x, _ in mpm_pairs]
        ys = [y for _, y in mpm_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpm_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    mpm_v09_corr = None
    if len(mpm_v09_pairs) >= 2:
        xs = [x for x, _ in mpm_v09_pairs]
        ys = [y for _, y in mpm_v09_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpm_v09_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_mode_influence = {
        "mode_bias_avg": (sum(mpm_bias_vals) / len(mpm_bias_vals)) if mpm_bias_vals else None,
        "mode_bias_latest": (mpm_bias_vals[-1] if mpm_bias_vals else None),
        "mode_bias_v0_9_avg": (
            (sum(mpm_bias_v09_vals) / len(mpm_bias_v09_vals)) if mpm_bias_v09_vals else None
        ),
        "mode_bias_v0_9_latest": (mpm_bias_v09_vals[-1] if mpm_bias_v09_vals else None),
        "mode_bias_coherence_avg": (
            (sum(mpm_bias_coherence_vals) / len(mpm_bias_coherence_vals))
            if mpm_bias_coherence_vals
            else None
        ),
        "mode_bias_self_audit_avg": (
            (sum(mpm_bias_self_audit_vals) / len(mpm_bias_self_audit_vals))
            if mpm_bias_self_audit_vals
            else None
        ),
        "score_after_mode_avg": (sum(mpm_score_vals) / len(mpm_score_vals)) if mpm_score_vals else None,
        "score_after_mode_v0_9_avg": (
            (sum(mpm_score_v09_vals) / len(mpm_score_v09_vals)) if mpm_score_v09_vals else None
        ),
        "mode_switch_histogram": dict(mpm_mode_counts),
        "mode_switch_histogram_v0_9": dict(mpm_mode_v09_counts),
        "coherence_state_histogram": dict(mpm_coherence_states),
        "self_audit_state_histogram": dict(mpm_self_audit_states),
        "mode_bias_success_corr": mpm_corr,
        "mode_bias_v0_9_success_corr": mpm_v09_corr,
        "timeline": mpm_timeline[-40:],
    }
    mpc2_vals: List[float] = []
    mpc2_inf_vals: List[float] = []
    mpc2_score_vals: List[float] = []
    mpc2_state_counts: Dict[str, int] = defaultdict(int)
    mpc2_audit_counts: Dict[str, int] = defaultdict(int)
    mpc2_pairs: List[tuple[float, float]] = []
    mpc2_timeline: List[Dict[str, Any]] = []
    for rec in records:
        c = _safe_float(rec.get("meta_policy_coherence_score"))
        i = _safe_float(rec.get("meta_policy_coherence_influence"))
        s = _safe_float(rec.get("score_after_meta_policy_coherence"))
        st = str(rec.get("meta_policy_coherence_state") or "").strip()
        au = str(rec.get("meta_policy_self_audit_state") or "").strip()
        if c is not None:
            mpc2_vals.append(float(c))
            if rec.get("success") is not None:
                mpc2_pairs.append((float(c), 1.0 if bool(rec.get("success")) else 0.0))
        if i is not None:
            mpc2_inf_vals.append(float(i))
        if s is not None:
            mpc2_score_vals.append(float(s))
        if st:
            mpc2_state_counts[st] += 1
        if au:
            mpc2_audit_counts[au] += 1
        mpc2_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "coherence_score": c,
                "coherence_state": st,
                "self_audit_state": au,
                "coherence_influence": i,
                "score_after_coherence": s,
            }
        )
    mpc2_corr = None
    if len(mpc2_pairs) >= 2:
        xs = [x for x, _ in mpc2_pairs]
        ys = [y for _, y in mpc2_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpc2_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_coherence = {
        "coherence_score_avg": (sum(mpc2_vals) / len(mpc2_vals)) if mpc2_vals else None,
        "coherence_score_latest": (mpc2_vals[-1] if mpc2_vals else None),
        "coherence_influence_avg": (sum(mpc2_inf_vals) / len(mpc2_inf_vals)) if mpc2_inf_vals else None,
        "coherence_influence_latest": (mpc2_inf_vals[-1] if mpc2_inf_vals else None),
        "score_after_coherence_avg": (sum(mpc2_score_vals) / len(mpc2_score_vals)) if mpc2_score_vals else None,
        "score_after_coherence_latest": (mpc2_score_vals[-1] if mpc2_score_vals else None),
        "coherence_state_histogram": dict(mpc2_state_counts),
        "self_audit_state_histogram": dict(mpc2_audit_counts),
        "coherence_success_corr": mpc2_corr,
        "timeline": mpc2_timeline[-40:],
    }
    mpo_loss_vals: List[float] = []
    mpo_update_vals: List[float] = []
    mpo_param_vals: List[float] = []
    mpo_score_vals: List[float] = []
    mpo_pairs: List[tuple[float, float]] = []
    mpo_timeline: List[Dict[str, Any]] = []
    for rec in records:
        loss = _safe_float(rec.get("meta_policy_optimizer_loss"))
        upd = _safe_float(rec.get("meta_policy_optimizer_update_norm"))
        prm = _safe_float(rec.get("meta_policy_optimizer_param_norm"))
        sc = _safe_float(rec.get("score_after_meta_policy_optimizer"))
        if loss is not None:
            mpo_loss_vals.append(float(loss))
            if rec.get("success") is not None:
                mpo_pairs.append((float(loss), 1.0 if bool(rec.get("success")) else 0.0))
        if upd is not None:
            mpo_update_vals.append(float(upd))
        if prm is not None:
            mpo_param_vals.append(float(prm))
        if sc is not None:
            mpo_score_vals.append(float(sc))
        mpo_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "loss": loss,
                "update_norm": upd,
                "param_norm": prm,
                "score_after_optimizer": sc,
            }
        )
    mpo_corr = None
    if len(mpo_pairs) >= 2:
        xs = [x for x, _ in mpo_pairs]
        ys = [y for _, y in mpo_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpo_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_optimizer = {
        "avg_loss": (sum(mpo_loss_vals) / len(mpo_loss_vals)) if mpo_loss_vals else None,
        "latest_loss": (mpo_loss_vals[-1] if mpo_loss_vals else None),
        "avg_update_norm": (sum(mpo_update_vals) / len(mpo_update_vals)) if mpo_update_vals else None,
        "latest_update_norm": (mpo_update_vals[-1] if mpo_update_vals else None),
        "avg_param_norm": (sum(mpo_param_vals) / len(mpo_param_vals)) if mpo_param_vals else None,
        "latest_param_norm": (mpo_param_vals[-1] if mpo_param_vals else None),
        "avg_score_after_optimizer": (sum(mpo_score_vals) / len(mpo_score_vals)) if mpo_score_vals else None,
        "latest_score_after_optimizer": (mpo_score_vals[-1] if mpo_score_vals else None),
        "loss_success_corr": mpo_corr,
        "timeline": mpo_timeline[-40:],
    }
    mos_grad_vals: List[float] = []
    mos_upd_vals: List[float] = []
    mos_param_vals: List[float] = []
    mos_lr_vals: List[float] = []
    mos_corr_vals: List[float] = []
    mos_score_vals: List[float] = []
    mos_state_counts: Counter[str] = Counter()
    mos_timeline: List[Dict[str, Any]] = []
    for rec in records:
        g = _safe_float(rec.get("smoothed_grad_norm"))
        u = _safe_float(rec.get("smoothed_update_norm"))
        p = _safe_float(rec.get("smoothed_param_norm"))
        lr = _safe_float(rec.get("effective_lr"))
        cm = _safe_float(rec.get("coherence_correction_mag"))
        sc = _safe_float(rec.get("score_after_optimizer_v1_1"))
        st = str(rec.get("optimizer_stability_state") or "").strip()
        if g is not None:
            mos_grad_vals.append(float(g))
        if u is not None:
            mos_upd_vals.append(float(u))
        if p is not None:
            mos_param_vals.append(float(p))
        if lr is not None:
            mos_lr_vals.append(float(lr))
        if cm is not None:
            mos_corr_vals.append(float(cm))
        if sc is not None:
            mos_score_vals.append(float(sc))
        if st:
            mos_state_counts[st] += 1
        mos_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "smoothed_grad_norm": g,
                "smoothed_update_norm": u,
                "smoothed_param_norm": p,
                "effective_lr": lr,
                "coherence_correction_mag": cm,
                "score_after_optimizer_v1_1": sc,
                "optimizer_stability_state": st,
            }
        )
    optimizer_stability = {
        "avg_smoothed_grad_norm": (sum(mos_grad_vals) / len(mos_grad_vals)) if mos_grad_vals else None,
        "latest_smoothed_grad_norm": (mos_grad_vals[-1] if mos_grad_vals else None),
        "avg_smoothed_update_norm": (sum(mos_upd_vals) / len(mos_upd_vals)) if mos_upd_vals else None,
        "latest_smoothed_update_norm": (mos_upd_vals[-1] if mos_upd_vals else None),
        "avg_smoothed_param_norm": (sum(mos_param_vals) / len(mos_param_vals)) if mos_param_vals else None,
        "latest_smoothed_param_norm": (mos_param_vals[-1] if mos_param_vals else None),
        "avg_effective_lr": (sum(mos_lr_vals) / len(mos_lr_vals)) if mos_lr_vals else None,
        "latest_effective_lr": (mos_lr_vals[-1] if mos_lr_vals else None),
        "avg_coherence_correction_mag": (sum(mos_corr_vals) / len(mos_corr_vals)) if mos_corr_vals else None,
        "latest_coherence_correction_mag": (mos_corr_vals[-1] if mos_corr_vals else None),
        "avg_score_after_optimizer_v1_1": (sum(mos_score_vals) / len(mos_score_vals)) if mos_score_vals else None,
        "latest_score_after_optimizer_v1_1": (mos_score_vals[-1] if mos_score_vals else None),
        "optimizer_stability_state_histogram": dict(mos_state_counts),
        "timeline": mos_timeline[-40:],
    }
    moc_mode_counts: Counter[str] = Counter()
    moc_bias_vals: List[float] = []
    moc_effect_vals: List[float] = []
    moc_score_vals: List[float] = []
    moc_feedback_vals: List[float] = []
    moc_pairs: List[tuple[float, float]] = []
    moc_timeline: List[Dict[str, Any]] = []
    for rec in records:
        mode = str(rec.get("optimizer_mode_v1_2") or "").strip()
        bias = _safe_float(rec.get("optimizer_direction_bias_v1_2"))
        eff = _safe_float(rec.get("optimizer_coupling_effect_v1_2"))
        sc = _safe_float(rec.get("score_after_optimizer_v1_2"))
        fb = _safe_float(rec.get("meta_policy_stability_feedback_v1_2"))
        if mode:
            moc_mode_counts[mode] += 1
        if bias is not None:
            moc_bias_vals.append(float(bias))
        if eff is not None:
            moc_effect_vals.append(float(eff))
            if rec.get("success") is not None:
                moc_pairs.append((float(eff), 1.0 if bool(rec.get("success")) else 0.0))
        if sc is not None:
            moc_score_vals.append(float(sc))
        if fb is not None:
            moc_feedback_vals.append(float(fb))
        moc_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "optimizer_mode_v1_2": mode,
                "direction_bias_v1_2": bias,
                "coupling_effect_v1_2": eff,
                "score_after_optimizer_v1_2": sc,
                "meta_policy_stability_feedback_v1_2": fb,
            }
        )
    moc_corr = None
    if len(moc_pairs) >= 2:
        xs = [x for x, _ in moc_pairs]
        ys = [y for _, y in moc_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            moc_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    optimizer_coupling = {
        "mode_histogram_v1_2": dict(moc_mode_counts),
        "avg_direction_bias_v1_2": (sum(moc_bias_vals) / len(moc_bias_vals)) if moc_bias_vals else None,
        "latest_direction_bias_v1_2": (moc_bias_vals[-1] if moc_bias_vals else None),
        "avg_coupling_effect_v1_2": (sum(moc_effect_vals) / len(moc_effect_vals)) if moc_effect_vals else None,
        "latest_coupling_effect_v1_2": (moc_effect_vals[-1] if moc_effect_vals else None),
        "avg_score_after_optimizer_v1_2": (sum(moc_score_vals) / len(moc_score_vals)) if moc_score_vals else None,
        "latest_score_after_optimizer_v1_2": (moc_score_vals[-1] if moc_score_vals else None),
        "avg_meta_policy_stability_feedback_v1_2": (
            (sum(moc_feedback_vals) / len(moc_feedback_vals)) if moc_feedback_vals else None
        ),
        "latest_meta_policy_stability_feedback_v1_2": (
            moc_feedback_vals[-1] if moc_feedback_vals else None
        ),
        "coupling_success_corr_v1_2": moc_corr,
        "timeline": moc_timeline[-40:],
    }
    mpcv_idx_vals: List[float] = []
    mpcv_corr_vals: List[float] = []
    mpcv_score_vals: List[float] = []
    mpcv_class_counts: Counter[str] = Counter()
    mpcv_pairs: List[tuple[float, float]] = []
    mpcv_timeline: List[Dict[str, Any]] = []
    for rec in records:
        idx = _safe_float(rec.get("meta_policy_convergence_index"))
        corr = _safe_float(rec.get("optimizer_convergence_correction"))
        sc = _safe_float(rec.get("score_after_optimizer_v1_3"))
        cls = str(rec.get("meta_policy_convergence_class") or "").strip()
        if idx is not None:
            mpcv_idx_vals.append(float(idx))
            if rec.get("success") is not None:
                mpcv_pairs.append((float(idx), 1.0 if bool(rec.get("success")) else 0.0))
        if corr is not None:
            mpcv_corr_vals.append(float(corr))
        if sc is not None:
            mpcv_score_vals.append(float(sc))
        if cls:
            mpcv_class_counts[cls] += 1
        mpcv_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "meta_policy_convergence_index": idx,
                "meta_policy_convergence_class": cls,
                "optimizer_convergence_correction": corr,
                "score_after_optimizer_v1_3": sc,
            }
        )
    mpcv_corr = None
    if len(mpcv_pairs) >= 2:
        xs = [x for x, _ in mpcv_pairs]
        ys = [y for _, y in mpcv_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            mpcv_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    meta_policy_convergence = {
        "avg_meta_policy_convergence_index": (
            (sum(mpcv_idx_vals) / len(mpcv_idx_vals)) if mpcv_idx_vals else None
        ),
        "latest_meta_policy_convergence_index": (mpcv_idx_vals[-1] if mpcv_idx_vals else None),
        "avg_optimizer_convergence_correction": (
            (sum(mpcv_corr_vals) / len(mpcv_corr_vals)) if mpcv_corr_vals else None
        ),
        "latest_optimizer_convergence_correction": (
            mpcv_corr_vals[-1] if mpcv_corr_vals else None
        ),
        "avg_score_after_optimizer_v1_3": (
            (sum(mpcv_score_vals) / len(mpcv_score_vals)) if mpcv_score_vals else None
        ),
        "latest_score_after_optimizer_v1_3": (mpcv_score_vals[-1] if mpcv_score_vals else None),
        "meta_policy_convergence_class_histogram": dict(mpcv_class_counts),
        "convergence_success_corr": mpcv_corr,
        "timeline": mpcv_timeline[-40:],
    }
    etl_reward_vals: List[float] = []
    etl_xp_vals: List[float] = []
    etl_raw_vals: List[float] = []
    etl_adj_vals: List[float] = []
    etl_final_vals: List[float] = []
    etl_score_vals: List[float] = []
    etl_pairs: List[tuple[float, float]] = []
    etl_timeline: List[Dict[str, Any]] = []
    for rec in records:
        reward = _safe_float(rec.get("evolution_reward"))
        xp = _safe_float(rec.get("evolution_trigger_xp"))
        raw = _safe_float(rec.get("evolution_trigger_raw"))
        adj = _safe_float(rec.get("evolution_trigger_adjustment"))
        final = _safe_float(rec.get("evolution_trigger_final"))
        sc = _safe_float(rec.get("score_after_evolution_trigger_learning"))
        if reward is not None:
            etl_reward_vals.append(float(reward))
        if xp is not None:
            etl_xp_vals.append(float(xp))
        if raw is not None:
            etl_raw_vals.append(float(raw))
        if adj is not None:
            etl_adj_vals.append(float(adj))
        if final is not None:
            etl_final_vals.append(float(final))
            if rec.get("success") is not None:
                etl_pairs.append((float(final), 1.0 if bool(rec.get("success")) else 0.0))
        if sc is not None:
            etl_score_vals.append(float(sc))
        etl_timeline.append(
            {
                "timestamp": str(rec.get("timestamp") or ""),
                "evolution_reward": reward,
                "evolution_trigger_xp": xp,
                "evolution_trigger_raw": raw,
                "evolution_trigger_adjustment": adj,
                "evolution_trigger_final": final,
                "score_after_evolution_trigger_learning": sc,
            }
        )
    etl_corr = None
    if len(etl_pairs) >= 2:
        xs = [x for x, _ in etl_pairs]
        ys = [y for _, y in etl_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            etl_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)
    evolution_trigger_learning = {
        "avg_evolution_reward": (sum(etl_reward_vals) / len(etl_reward_vals)) if etl_reward_vals else None,
        "latest_evolution_reward": (etl_reward_vals[-1] if etl_reward_vals else None),
        "avg_evolution_trigger_xp": (sum(etl_xp_vals) / len(etl_xp_vals)) if etl_xp_vals else None,
        "latest_evolution_trigger_xp": (etl_xp_vals[-1] if etl_xp_vals else None),
        "avg_evolution_trigger_raw": (sum(etl_raw_vals) / len(etl_raw_vals)) if etl_raw_vals else None,
        "latest_evolution_trigger_raw": (etl_raw_vals[-1] if etl_raw_vals else None),
        "avg_evolution_trigger_adjustment": (sum(etl_adj_vals) / len(etl_adj_vals)) if etl_adj_vals else None,
        "latest_evolution_trigger_adjustment": (etl_adj_vals[-1] if etl_adj_vals else None),
        "avg_evolution_trigger_final": (sum(etl_final_vals) / len(etl_final_vals)) if etl_final_vals else None,
        "latest_evolution_trigger_final": (etl_final_vals[-1] if etl_final_vals else None),
        "avg_score_after_evolution_trigger_learning": (
            (sum(etl_score_vals) / len(etl_score_vals)) if etl_score_vals else None
        ),
        "latest_score_after_evolution_trigger_learning": (
            etl_score_vals[-1] if etl_score_vals else None
        ),
        "evolution_trigger_success_corr": etl_corr,
        "timeline": etl_timeline[-40:],
    }
    # Fusion drift detector (lightweight)
    fusion_mode_counts: Dict[str, int] = defaultdict(int)
    fusion_cause_counts: Dict[str, int] = defaultdict(int)
    for rec in records:
        if _safe_float(rec.get("fusion_prior_used")) is None:
            continue
        fusion_mode_counts[str(rec.get("fusion_mode_used") or rec.get("strategy_mode") or "unknown")] += 1
        fusion_cause_counts[str(rec.get("fusion_cause_used") or rec.get("router_dominant_cause") or "unknown")] += 1
    total_modes = float(sum(fusion_mode_counts.values()))
    fusion_mode_entropy = None
    if total_modes > 0:
        probs = [c / total_modes for c in fusion_mode_counts.values() if c > 0]
        raw_entropy = -sum(p * __import__("math").log(p + 1e-9) for p in probs)
        max_entropy = __import__("math").log(max(1, len(fusion_mode_counts)))
        fusion_mode_entropy = (raw_entropy / max_entropy) if max_entropy > 1e-9 else 0.0

    fusion_rows = [r for r in records if _safe_float(r.get("fusion_prior_used")) is not None]
    mid = max(1, len(fusion_rows) // 2)
    left = fusion_rows[:mid]
    right = fusion_rows[mid:]

    def _cause_dist(rows):
        d = defaultdict(float)
        n = float(len(rows))
        if n <= 0:
            return d
        for row in rows:
            key = str(row.get("fusion_cause_used") or row.get("router_dominant_cause") or "unknown")
            d[key] += 1.0 / n
        return d

    l = _cause_dist(left)
    r = _cause_dist(right)
    keys = set(l.keys()) | set(r.keys())
    fusion_cause_shift = 0.5 * sum(abs(l.get(k, 0.0) - r.get(k, 0.0)) for k in keys) if keys else 0.0

    def _corr(rows):
        pairs_local = []
        for row in rows:
            fp = _safe_float(row.get("fusion_prior_used"))
            if fp is None or row.get("success") is None:
                continue
            pairs_local.append((fp, 1.0 if bool(row.get("success")) else 0.0))
        if len(pairs_local) < 2:
            return None
        xs = [x for x, _ in pairs_local]
        ys = [y for _, y in pairs_local]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx <= 1e-9 or deny <= 1e-9:
            return None
        return sum(a * b for a, b in zip(dx, dy)) / (denx * deny)

    c1 = _corr(left)
    c2 = _corr(right)
    fusion_success_corr_delta = (c2 - c1) if (c1 is not None and c2 is not None) else None
    fusion_needs_rebalance = False
    if fusion_mode_entropy is not None and fusion_mode_entropy < 0.40:
        fusion_needs_rebalance = True
    if fusion_cause_shift > 0.35:
        fusion_needs_rebalance = True
    if fusion_success_corr_delta is not None and fusion_success_corr_delta < -0.15:
        fusion_needs_rebalance = True

    # Panel 5: correlations
    sigma_pairs = [
        (1.0 if bool(r.get("success")) else 0.0, _safe_float((r.get("metrics") or {}).get("sigma_after")))
        for r in records
        if isinstance(r.get("metrics"), Mapping)
    ]
    sigma_pairs = [(x, y) for x, y in sigma_pairs if y is not None]
    corr = None
    if len(sigma_pairs) >= 2:
        xs = [x for x, _ in sigma_pairs]
        ys = [y for _, y in sigma_pairs]
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        dx = [x - mx for x in xs]
        dy = [y - my for y in ys]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > 1e-9 and deny > 1e-9:
            corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "panels": {
            "trends": trends,
            "node_failure": {
                "nodes": nodes,
                "failure_types": failures,
                "matrix": node_failure_matrix,
            },
            "mini_success": mini_summary,
            "patch_effect": patch_effect,
            "mode_failure_heatmap": {
                "modes": modes,
                "failure_types": failure_types,
                "matrix": mode_failure_matrix,
            },
            "router_cause_metrics": cause_metrics,
            "cause_mode_matrix": {
                "causes": causes,
                "router_modes": router_modes,
                "matrix": cause_mode_matrix,
            },
            "patch_effect_by_cause": patch_effect_by_cause,
            "patch_strategy_effectiveness": {
                "strategy_success": strategy_success,
                "strategy_violation": strategy_violation,
                "strategy_fallback": strategy_fallback,
                "strategy_failure_counts": {k: dict(v) for k, v in strategy_failure_type.items()},
            },
            "patch_strategy_xp": xp_state,
            "patch_strategy_xp_timeline": xp_timeline,
            "sequence_patterns": {
                "record_count": len(seq_rows),
                "top_sequences": top_sequences,
                "sequence_failure_heatmap": {k: dict(v) for k, v in seq_failure_heatmap.items()},
                "patch_matrix": {k: dict(v) for k, v in seq_patch_matrix.items()},
            },
            "interaction_patterns": {
                "record_count": len(interaction_rows),
                "top_edges": interaction_top_edges,
                "edge_patch_matrix": {k: dict(v) for k, v in interaction_patch.items()},
            },
            "interaction_gamma_by_mode": interaction_gamma_by_mode,
            "interaction_gamma_by_cause": interaction_gamma_by_cause,
            "interaction_gamma_timeline": interaction_gamma_timeline,
            "interaction_gamma_xp_by_mode": interaction_gamma_xp_by_mode,
            "interaction_gamma_xp_by_cause": interaction_gamma_xp_by_cause,
            "interaction_gamma_hyper_by_mode": interaction_gamma_hyper_by_mode,
            "interaction_gamma_hyper_by_cause": interaction_gamma_hyper_by_cause,
            "interaction_gamma_hyper_timeline": interaction_gamma_hyper_timeline,
            "interaction_gamma_reward_by_mode": interaction_gamma_reward_by_mode,
            "interaction_gamma_reward_by_cause": interaction_gamma_reward_by_cause,
            "interaction_gamma_reward_timeline": interaction_gamma_reward_timeline,
            "interaction_gamma_reward_hyper_by_mode": interaction_gamma_reward_hyper_by_mode,
            "interaction_gamma_reward_hyper_by_cause": interaction_gamma_reward_hyper_by_cause,
            "interaction_gamma_reward_hyper_timeline": interaction_gamma_reward_hyper_timeline,
            "fusion_by_mode": fusion_by_mode,
            "fusion_by_cause": fusion_by_cause,
            "fusion_timeline": fusion_timeline,
            "fusion_top_combinations": fusion_top_combinations[:20],
            "fusion_constellation": {
                "modes": fusion_modes,
                "causes": fusion_causes,
                "points": fusion_constellation_points[:200],
            },
            "fusion_clusters": fusion_clusters.get("clusters", []),
            "fusion_path_timeline": fusion_path_timeline,
            "fusion_transitions": fusion_transitions,
            "fusion_transition_prior_stats": fusion_transition_prior_stats,
            "fusion_stability_stats": fusion_stability_stats,
            "fusion_stable_patterns": stable_patterns,
            "fusion_stable_pattern_influence": fusion_stable_pattern_influence,
            "fusion_stable_pattern_temporal": fusion_stable_pattern_temporal,
            "fusion_stable_pattern_forecast": fusion_stable_pattern_forecast,
            "fusion_global_stability": fusion_global_stability,
            "fusion_propagation": fusion_propagation,
            "fusion_propagation_distribution": fusion_propagation_distribution,
            "fusion_propagation_temporal": fusion_propagation_temporal,
            "fusion_propagation_xp": fusion_propagation_xp,
            "meta_policy_fingerprint": meta_policy_fingerprint,
            "meta_policy_drift": meta_policy_drift,
            "meta_policy_transition": meta_policy_transition,
            "meta_policy_forecast": meta_policy_forecast,
            "meta_policy_influence": meta_policy_influence,
            "meta_policy_cross_influence": meta_policy_cross_influence,
            "meta_policy_mode_influence": meta_policy_mode_influence,
            "meta_policy_coherence": meta_policy_coherence,
            "meta_policy_optimizer": meta_policy_optimizer,
            "optimizer_stability": optimizer_stability,
            "optimizer_coupling": optimizer_coupling,
            "meta_policy_convergence": meta_policy_convergence,
            "evolution_trigger_learning": evolution_trigger_learning,
            "fusion_drift": {
                "fusion_mode_entropy": fusion_mode_entropy,
                "fusion_cause_shift": fusion_cause_shift,
                "fusion_success_corr_delta": fusion_success_corr_delta,
                "needs_rebalance": fusion_needs_rebalance,
            },
            "lambda_seq_stats": lambda_seq_stats,
            "lambda_seq_by_mode": lambda_seq_by_mode,
            "lambda_seq_by_cause": lambda_seq_by_cause,
            "lambda_seq_timeline": lambda_seq_timeline,
            "lambda_seq_xp_by_mode": lambda_xp_by_mode,
            "lambda_seq_xp_by_cause": lambda_xp_by_cause,
            "lambda_seq_xp_timeline": lambda_xp_timeline,
            "beta_seq_xp_by_mode": beta_seq_xp_by_mode,
            "beta_seq_xp_by_cause": beta_seq_xp_by_cause,
            "beta_seq_xp_timeline": beta_seq_xp_timeline,
            "beta_seq_correlation": beta_seq_correlation,
            "beta_seq_meta_by_mode": beta_meta_by_mode,
            "beta_seq_meta_by_cause": beta_meta_by_cause,
            "beta_seq_hyper_by_mode": beta_hyper_by_mode,
            "beta_seq_hyper_by_cause": beta_hyper_by_cause,
            "correlations": {
                "step_success_vs_sigma_corr": corr,
                "lambda_seq_vs_success_corr": lambda_success_corr,
                "lambda_seq_xp_vs_success_corr": lambda_success_corr,
                "beta_seq_meta_vs_success_corr": beta_seq_correlation,
                "interaction_gamma_vs_success_corr": interaction_gamma_success_corr,
                "interaction_gamma_hyper_alpha_corr": interaction_gamma_hyper_alpha_corr,
                "interaction_gamma_hyper_decay_corr": interaction_gamma_hyper_decay_corr,
                "interaction_gamma_reward_corr": interaction_gamma_reward_corr,
                "interaction_gamma_reward_hyper_corr": interaction_gamma_reward_hyper_corr,
                "fusion_success_corr": fusion_success_corr,
            },
        },
    }


def render_html(payload: Mapping[str, Any]) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Step Learning Dashboard</title>
  <style>
    body {{ font-family: "Segoe UI", "Yu Gothic UI", sans-serif; background: #f5f7fb; margin: 0; color: #172033; }}
    .wrap {{ max-width: 1200px; margin: 18px auto; padding: 0 12px; }}
    .card {{ background: #fff; border: 1px solid #d8e1ee; border-radius: 10px; padding: 10px; margin-bottom: 10px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid #e2e8f0; padding: 6px 8px; font-size: 12px; text-align: left; }}
    .meta {{ color: #64748b; font-size: 12px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="card">
      <h2>Step Learning Dashboard</h2>
      <div class="meta">generated_utc: <span id="g"></span> / records: <span id="c"></span></div>
    </div>
    <div class="card"><h3>Step Success Trends</h3><table id="t1"></table></div>
    <div class="card"><h3>Node x FailureType Heatmap</h3><table id="t2"></table></div>
    <div class="card"><h3>Mini x Success Rate Matrix</h3><table id="t3"></table></div>
    <div class="card"><h3>Patch Effect</h3><table id="t4"></table></div>
    <div class="card"><h3>Mode x FailureType Heatmap</h3><table id="t5"></table></div>
    <div class="card"><h3>Router DominantCause x Step Metrics</h3><table id="t6"></table></div>
    <div class="card"><h3>Patch Effect x Router Cause</h3><table id="t7"></table></div>
    <div class="card"><h3>Cause x RouterMode Matrix</h3><table id="t8"></table></div>
    <div class="card"><h3>Patch Strategy Effectiveness</h3><table id="t9"></table></div>
    <div class="card"><h3>Patch Strategy XP</h3><table id="t10"></table></div>
    <div class="card"><h3>Patch Strategy XP Timeline</h3><table id="t11"></table></div>
    <div class="card"><h3>Sequence Pattern Effectiveness</h3><table id="t12"></table></div>
    <div class="card"><h3>Sequence × Patch Matrix</h3><table id="t13"></table></div>
    <div class="card"><h3>Sequence Failure Heatmap</h3><table id="t14"></table></div>
    <div class="card"><h3>Lambda Seq Timeline</h3><table id="t15"></table></div>
    <div class="card"><h3>Mode別 Lambda Average</h3><table id="t16"></table></div>
    <div class="card"><h3>Cause × Lambda Heatmap</h3><table id="t17"></table></div>
    <div class="card"><h3>Mode × Lambda Seq XP Heatmap</h3><table id="t18"></table></div>
    <div class="card"><h3>Cause × Lambda Seq XP Heatmap</h3><table id="t19"></table></div>
    <div class="card"><h3>Mode × (base_beta / beta_gain) Heatmap</h3><table id="t20"></table></div>
    <div class="card"><h3>Cause × (base_beta / beta_gain) Heatmap</h3><table id="t21"></table></div>
    <div class="card"><h3>Mode × (alpha / decay) Heatmap</h3><table id="t22"></table></div>
    <div class="card"><h3>Cause × (alpha / decay) Heatmap</h3><table id="t23"></table></div>
    <div class="card"><h3>Correlation Explorer</h3><table id="t24"></table></div>
    <div class="card"><h3>Interaction Top Edges</h3><table id="t25"></table></div>
    <div class="card"><h3>Interaction Edge × Patch Matrix</h3><table id="t26"></table></div>
    <div class="card"><h3>Interaction Gamma (Mode)</h3><table id="t27"></table></div>
    <div class="card"><h3>Interaction Gamma (Cause)</h3><table id="t28"></table></div>
    <div class="card"><h3>Interaction Gamma Timeline</h3><table id="t29"></table></div>
    <div class="card"><h3>Interaction Gamma XP (Mode/Cause)</h3><table id="t30"></table></div>
    <div class="card"><h3>Interaction Gamma Hyper (Mode/Cause)</h3><table id="t31"></table></div>
    <div class="card"><h3>Interaction Gamma Hyper Timeline</h3><table id="t32"></table></div>
    <div class="card"><h3>Reward Gain Matrix (Mode/Cause)</h3><table id="t33"></table></div>
    <div class="card"><h3>Reward Gain Timeline</h3><table id="t34"></table></div>
    <div class="card"><h3>Reward Hyper (alpha/decay) Matrix</h3><table id="t35"></table></div>
    <div class="card"><h3>Reward Hyper Timeline</h3><table id="t36"></table></div>
    <div class="card"><h3>Fusion Top Combinations</h3><table id="t37"></table></div>
    <div class="card"><h3>Fusion Prior Timeline</h3><table id="t38"></table></div>
    <div class="card"><h3>Fusion By Mode/Cause</h3><table id="t39"></table></div>
    <div class="card"><h3>Fusion Drift Detector</h3><table id="t40"></table></div>
    <div class="card"><h3>Fusion Constellation Map</h3><table id="t41"></table></div>
    <div class="card"><h3>Fusion Path Timeline</h3><table id="t42"></table></div>
    <div class="card"><h3>Fusion Cluster Summary</h3><table id="t43"></table></div>
    <div class="card"><h3>Fusion Transition Points</h3><table id="t44"></table></div>
    <div class="card"><h3>Fusion Transition Prior</h3><table id="t45"></table></div>
    <div class="card"><h3>Fusion Stability Index</h3><table id="t46"></table></div>
    <div class="card"><h3>Fusion Stable Patterns (E6)</h3><table id="t47"></table></div>
    <div class="card"><h3>Fusion Stable Pattern Influence</h3><table id="t48"></table></div>
    <div class="card"><h3>Fusion Stable Pattern Temporal Influence</h3><table id="t49"></table></div>
    <div class="card"><h3>Fusion Stable Pattern Drift & Forecast</h3><table id="t50"></table></div>
    <div class="card"><h3>Fusion Stable Pattern Forecast Influence</h3><table id="t51"></table></div>
    <div class="card"><h3>Forecast Stability Gate</h3><table id="t52"></table></div>
    <div class="card"><h3>Global Stability (E6 Final)</h3><table id="t53"></table></div>
    <div class="card"><h3>Stability Propagation Influence</h3><table id="t54"></table></div>
    <div class="card"><h3>Propagation Distribution (E7)</h3><table id="t55"></table></div>
    <div class="card"><h3>Propagation Temporal Learning (E7 v0.3)</h3><table id="t56"></table></div>
    <div class="card"><h3>Propagation XP Learning (E7 v0.4)</h3><table id="t57"></table></div>
    <div class="card"><h3>Propagation XP Adaptation (E7 v0.5)</h3><table id="t58"></table></div>
    <div class="card"><h3>XP Stability Gate (E7 v0.6)</h3><table id="t59"></table></div>
    <div class="card"><h3>XP Regime Adaptive Control (E7 v0.7)</h3><table id="t60"></table></div>
    <div class="card"><h3>Meta-Policy Fingerprint (E8 v0.1)</h3><table id="t61"></table></div>
    <div class="card"><h3>Meta-Policy Drift (E8 v0.2)</h3><table id="t62"></table></div>
    <div class="card"><h3>Meta-Policy Transition (E8 v0.3)</h3><table id="t63"></table></div>
    <div class="card"><h3>Meta-Policy Forecast (E8 v0.4)</h3><table id="t64"></table></div>
    <div class="card"><h3>Meta-Policy Influence (E8 v0.5)</h3><table id="t65"></table></div>
    <div class="card"><h3>Meta-Policy Cross Influence (E8 v0.6)</h3><table id="t66"></table></div>
    <div class="card"><h3>Meta-Policy Mode Router (E8 v0.7)</h3><table id="t67"></table></div>
    <div class="card"><h3>Meta-Policy Coherence & Self-Audit (E8 v0.8)</h3><table id="t68"></table></div>
    <div class="card"><h3>Meta-Policy Coherence → Mode Router Influence (E8 v0.9)</h3><table id="t69"></table></div>
    <div class="card"><h3>Meta-Policy Optimizer (E9 v1.0)</h3><table id="t70"></table></div>
    <div class="card"><h3>Optimizer Stability Layer (E9 v1.1)</h3><table id="t71"></table></div>
    <div class="card"><h3>Optimizer Coupling Layer (E9 v1.2)</h3><table id="t72"></table></div>
    <div class="card"><h3>Meta-Policy Convergence (E9 v1.3)</h3><table id="t73"></table></div>
    <div class="card"><h3>Evolution Trigger Learning (E10 v0.2)</h3><table id="t75"></table></div>
  </div>
  <script>
    const P = {data};
    const fmt = (v) => (v === null || v === undefined || Number.isNaN(v)) ? "n/a" : Number(v).toFixed(4);
    document.getElementById("g").textContent = P.generated_utc || "";
    document.getElementById("c").textContent = String(P.record_count || 0);

    const trends = (P.panels || {{}}).trends || [];
    document.getElementById("t1").innerHTML =
      "<thead><tr><th>bucket</th><th>success</th><th>schema_match</th><th>constraint_violation</th><th>fallback</th></tr></thead>" +
      "<tbody>" + trends.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.success_rate)}}</td><td>${{fmt(r.schema_match_rate)}}</td><td>${{fmt(r.constraint_violation_rate)}}</td><td>${{fmt(r.fallback_usage_rate)}}</td></tr>`).join("") + "</tbody>";

    const nf = (P.panels || {{}}).node_failure || {{}};
    const nodes = nf.nodes || [];
    const fs = nf.failure_types || [];
    const m = nf.matrix || [];
    const head2 = "<thead><tr><th>node</th>" + fs.map(x => `<th>${{x}}</th>`).join("") + "</tr></thead>";
    const body2 = "<tbody>" + nodes.map((n, i) => `<tr><td>${{n}}</td>${{(m[i] || []).map(v => `<td>${{v}}</td>`).join("")}}</tr>`).join("") + "</tbody>";
    document.getElementById("t2").innerHTML = head2 + body2;

    const ms = (P.panels || {{}}).mini_success || [];
    document.getElementById("t3").innerHTML =
      "<thead><tr><th>mini_id</th><th>success_rate</th><th>schema_match_rate</th><th>fallback_rate</th></tr></thead>" +
      "<tbody>" + ms.map(r => `<tr><td>${{r.mini_id}}</td><td>${{fmt(r.success_rate)}}</td><td>${{fmt(r.schema_match_rate)}}</td><td>${{fmt(r.fallback_rate)}}</td></tr>`).join("") + "</tbody>";

    const pe = (P.panels || {{}}).patch_effect || {{}};
    document.getElementById("t4").innerHTML =
      "<thead><tr><th>samples</th><th>success_rate</th><th>fallback_rate</th></tr></thead>" +
      `<tbody><tr><td>${{pe.samples || 0}}</td><td>${{fmt(pe.success_rate)}}</td><td>${{fmt(pe.fallback_rate)}}</td></tr></tbody>`;

    const mh = (P.panels || {{}}).mode_failure_heatmap || {{}};
    const modes = mh.modes || [];
    const ftypes = mh.failure_types || [];
    const mm = mh.matrix || [];
    const mHead = "<thead><tr><th>mode</th>" + ftypes.map(x => `<th>${{x}}</th>`).join("") + "</tr></thead>";
    const mBody = "<tbody>" + modes.map((mode, i) => `<tr><td>${{mode}}</td>${{(mm[i] || []).map(v => `<td>${{v}}</td>`).join("")}}</tr>`).join("") + "</tbody>";
    document.getElementById("t5").innerHTML = mHead + mBody;

    const cm = (P.panels || {{}}).router_cause_metrics || [];
    document.getElementById("t6").innerHTML =
      "<thead><tr><th>cause</th><th>samples</th><th>step_success</th><th>schema_match</th><th>fallback_usage</th></tr></thead>" +
      "<tbody>" + cm.map(r => `<tr><td>${{r.cause}}</td><td>${{r.samples || 0}}</td><td>${{fmt(r.step_success_rate)}}</td><td>${{fmt(r.schema_match_rate)}}</td><td>${{fmt(r.fallback_usage_rate)}}</td></tr>`).join("") + "</tbody>";

    const pbc = (P.panels || {{}}).patch_effect_by_cause || [];
    document.getElementById("t7").innerHTML =
      "<thead><tr><th>cause</th><th>fallback_success</th><th>non_fallback_success</th><th>fallback_rate</th></tr></thead>" +
      "<tbody>" + pbc.map(r => `<tr><td>${{r.cause}}</td><td>${{fmt(r.fallback_success_rate)}}</td><td>${{fmt(r.non_fallback_success_rate)}}</td><td>${{fmt(r.fallback_rate)}}</td></tr>`).join("") + "</tbody>";

    const cmx = (P.panels || {{}}).cause_mode_matrix || {{}};
    const cCauses = cmx.causes || [];
    const cModes = cmx.router_modes || [];
    const cMat = cmx.matrix || [];
    const cHead = "<thead><tr><th>cause</th>" + cModes.map(x => `<th>${{x}}</th>`).join("") + "</tr></thead>";
    const cBody = "<tbody>" + cCauses.map((cause, i) => `<tr><td>${{cause}}</td>${{(cMat[i] || []).map(v => `<td>${{v}}</td>`).join("")}}</tr>`).join("") + "</tbody>";
    document.getElementById("t8").innerHTML = cHead + cBody;

    const pse = (P.panels || {{}}).patch_strategy_effectiveness || {{}};
    const ss = pse.strategy_success || {{}};
    const sv = pse.strategy_violation || {{}};
    const sf = pse.strategy_fallback || {{}};
    const strategies = Object.keys(ss);
    document.getElementById("t9").innerHTML =
      "<thead><tr><th>strategy</th><th>success_rate</th><th>constraint_violation_rate</th><th>fallback_rate</th></tr></thead>" +
      "<tbody>" + strategies.sort().map(s => `<tr><td>${{s}}</td><td>${{fmt(ss[s])}}</td><td>${{fmt(sv[s])}}</td><td>${{fmt(sf[s])}}</td></tr>`).join("") + "</tbody>";

    const xp = (P.panels || {{}}).patch_strategy_xp || {{}};
    const xpKeys = Object.keys(xp).sort();
    document.getElementById("t10").innerHTML =
      "<thead><tr><th>strategy</th><th>success</th><th>fail</th><th>trials</th><th>alpha</th><th>decay</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + xpKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(xp[k].success)}}</td><td>${{fmt(xp[k].fail)}}</td><td>${{fmt(xp[k].trials)}}</td><td>${{fmt(xp[k].alpha)}}</td><td>${{fmt(xp[k].decay)}}</td><td>${{fmt(xp[k].rate)}}</td></tr>`).join("") + "</tbody>";

    const xpt = (P.panels || {{}}).patch_strategy_xp_timeline || [];
    const xptRows = [];
    xpt.forEach(entry => {{
      const b = entry.bucket || "";
      const ss = entry.strategies || {{}};
      Object.keys(ss).sort().forEach(k => {{
        xptRows.push(`<tr><td>${{b}}</td><td>${{k}}</td><td>${{fmt(ss[k].trials)}}</td><td>${{fmt(ss[k].success_rate)}}</td></tr>`);
      }});
    }});
    document.getElementById("t11").innerHTML =
      "<thead><tr><th>bucket</th><th>strategy</th><th>trials</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + xptRows.join("") + "</tbody>";

    const sp = (P.panels || {{}}).sequence_patterns || {{}};
    const topSeq = sp.top_sequences || [];
    document.getElementById("t12").innerHTML =
      "<thead><tr><th>sequence_key</th><th>count</th><th>success</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + topSeq.map(r => `<tr><td>${{r.sequence_key}}</td><td>${{fmt(r.count)}}</td><td>${{fmt(r.success)}}</td><td>${{fmt(r.rate)}}</td></tr>`).join("") + "</tbody>";

    const pm = sp.patch_matrix || {{}};
    const seqKeys = Object.keys(pm).sort();
    const patchCols = Array.from(new Set(seqKeys.flatMap(k => Object.keys(pm[k] || {{}})))).sort();
    const pmHead = "<thead><tr><th>sequence_key</th>" + patchCols.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
    const pmBody = "<tbody>" + seqKeys.map(k => `<tr><td>${{k}}</td>` + patchCols.map(c => `<td>${{(pm[k] || {{}})[c] || 0}}</td>`).join("") + "</tr>").join("") + "</tbody>";
    document.getElementById("t13").innerHTML = pmHead + pmBody;

    const sh = sp.sequence_failure_heatmap || {{}};
    const shKeys = Object.keys(sh).sort();
    const shCols = Array.from(new Set(shKeys.flatMap(k => Object.keys(sh[k] || {{}})))).sort();
    const shHead = "<thead><tr><th>sequence_key</th>" + shCols.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
    const shBody = "<tbody>" + shKeys.map(k => `<tr><td>${{k}}</td>` + shCols.map(c => `<td>${{(sh[k] || {{}})[c] || 0}}</td>`).join("") + "</tr>").join("") + "</tbody>";
    document.getElementById("t14").innerHTML = shHead + shBody;

    const lt = (P.panels || {{}}).lambda_seq_timeline || [];
    document.getElementById("t15").innerHTML =
      "<thead><tr><th>bucket</th><th>lambda_avg</th></tr></thead>" +
      "<tbody>" + lt.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.lambda_avg)}}</td></tr>`).join("") + "</tbody>";

    const lbm = (P.panels || {{}}).lambda_seq_by_mode || {{}};
    const lbmKeys = Object.keys(lbm).sort();
    document.getElementById("t16").innerHTML =
      "<thead><tr><th>mode</th><th>lambda_avg</th></tr></thead>" +
      "<tbody>" + lbmKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(lbm[k])}}</td></tr>`).join("") + "</tbody>";

    const lbc = (P.panels || {{}}).lambda_seq_by_cause || {{}};
    const lbcKeys = Object.keys(lbc).sort();
    document.getElementById("t17").innerHTML =
      "<thead><tr><th>cause</th><th>lambda_avg</th></tr></thead>" +
      "<tbody>" + lbcKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(lbc[k])}}</td></tr>`).join("") + "</tbody>";

    const lxm = (P.panels || {{}}).lambda_seq_xp_by_mode || {{}};
    const lxmKeys = Object.keys(lxm).sort();
    document.getElementById("t18").innerHTML =
      "<thead><tr><th>mode</th><th>xp</th><th>count</th><th>success_rate</th><th>alpha</th><th>decay</th></tr></thead>" +
      "<tbody>" + lxmKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(lxm[k].xp)}}</td><td>${{fmt(lxm[k].count)}}</td><td>${{fmt(lxm[k].success_rate)}}</td><td>${{fmt(lxm[k].alpha)}}</td><td>${{fmt(lxm[k].decay)}}</td></tr>`).join("") + "</tbody>";

    const lxc = (P.panels || {{}}).lambda_seq_xp_by_cause || {{}};
    const lxcKeys = Object.keys(lxc).sort();
    document.getElementById("t19").innerHTML =
      "<thead><tr><th>cause</th><th>xp</th><th>count</th><th>success_rate</th><th>alpha</th><th>decay</th></tr></thead>" +
      "<tbody>" + lxcKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(lxc[k].xp)}}</td><td>${{fmt(lxc[k].count)}}</td><td>${{fmt(lxc[k].success_rate)}}</td><td>${{fmt(lxc[k].alpha)}}</td><td>${{fmt(lxc[k].decay)}}</td></tr>`).join("") + "</tbody>";

    const bmm = (P.panels || {{}}).beta_seq_meta_by_mode || {{}};
    const bmmKeys = Object.keys(bmm).sort();
    document.getElementById("t20").innerHTML =
      "<thead><tr><th>mode</th><th>base_beta</th><th>beta_gain</th><th>xp</th><th>count</th></tr></thead>" +
      "<tbody>" + bmmKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(bmm[k].base_beta)}}</td><td>${{fmt(bmm[k].beta_gain)}}</td><td>${{fmt(bmm[k].xp)}}</td><td>${{fmt(bmm[k].count)}}</td></tr>`).join("") + "</tbody>";

    const bmc = (P.panels || {{}}).beta_seq_meta_by_cause || {{}};
    const bmcKeys = Object.keys(bmc).sort();
    document.getElementById("t21").innerHTML =
      "<thead><tr><th>cause</th><th>base_beta</th><th>beta_gain</th><th>xp</th><th>count</th></tr></thead>" +
      "<tbody>" + bmcKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(bmc[k].base_beta)}}</td><td>${{fmt(bmc[k].beta_gain)}}</td><td>${{fmt(bmc[k].xp)}}</td><td>${{fmt(bmc[k].count)}}</td></tr>`).join("") + "</tbody>";

    const bhm = (P.panels || {{}}).beta_seq_hyper_by_mode || {{}};
    const bhmKeys = Object.keys(bhm).sort();
    document.getElementById("t22").innerHTML =
      "<thead><tr><th>mode</th><th>alpha</th><th>decay</th><th>xp_alpha</th><th>xp_decay</th><th>count</th></tr></thead>" +
      "<tbody>" + bhmKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(bhm[k].alpha)}}</td><td>${{fmt(bhm[k].decay)}}</td><td>${{fmt(bhm[k].xp_alpha)}}</td><td>${{fmt(bhm[k].xp_decay)}}</td><td>${{fmt(bhm[k].count)}}</td></tr>`).join("") + "</tbody>";

    const bhc = (P.panels || {{}}).beta_seq_hyper_by_cause || {{}};
    const bhcKeys = Object.keys(bhc).sort();
    document.getElementById("t23").innerHTML =
      "<thead><tr><th>cause</th><th>alpha</th><th>decay</th><th>xp_alpha</th><th>xp_decay</th><th>count</th></tr></thead>" +
      "<tbody>" + bhcKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(bhc[k].alpha)}}</td><td>${{fmt(bhc[k].decay)}}</td><td>${{fmt(bhc[k].xp_alpha)}}</td><td>${{fmt(bhc[k].xp_decay)}}</td><td>${{fmt(bhc[k].count)}}</td></tr>`).join("") + "</tbody>";

    const corr = ((P.panels || {{}}).correlations || {{}}).step_success_vs_sigma_corr;
    const lcorr = ((P.panels || {{}}).correlations || {{}}).lambda_seq_vs_success_corr;
    const lxcorr = ((P.panels || {{}}).correlations || {{}}).lambda_seq_xp_vs_success_corr;
    const bmcorr = ((P.panels || {{}}).correlations || {{}}).beta_seq_meta_vs_success_corr;
    const igcorr = ((P.panels || {{}}).correlations || {{}}).interaction_gamma_vs_success_corr;
    const ighacorr = ((P.panels || {{}}).correlations || {{}}).interaction_gamma_hyper_alpha_corr;
    const ighdcorr = ((P.panels || {{}}).correlations || {{}}).interaction_gamma_hyper_decay_corr;
    const igrcorr = ((P.panels || {{}}).correlations || {{}}).interaction_gamma_reward_corr;
    const igrhcorr = ((P.panels || {{}}).correlations || {{}}).interaction_gamma_reward_hyper_corr;
    const fscorr = ((P.panels || {{}}).correlations || {{}}).fusion_success_corr;
    const lst = (P.panels || {{}}).lambda_seq_stats || {{}};
    document.getElementById("t24").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      `<tbody><tr><td>step_success_vs_sigma_corr</td><td>${{fmt(corr)}}</td></tr>` +
      `<tr><td>lambda_seq_vs_success_corr</td><td>${{fmt(lcorr)}}</td></tr>` +
      `<tr><td>lambda_seq_xp_vs_success_corr</td><td>${{fmt(lxcorr)}}</td></tr>` +
      `<tr><td>beta_seq_meta_vs_success_corr</td><td>${{fmt(bmcorr)}}</td></tr>` +
      `<tr><td>interaction_gamma_vs_success_corr</td><td>${{fmt(igcorr)}}</td></tr>` +
      `<tr><td>interaction_gamma_hyper_alpha_corr</td><td>${{fmt(ighacorr)}}</td></tr>` +
      `<tr><td>interaction_gamma_hyper_decay_corr</td><td>${{fmt(ighdcorr)}}</td></tr>` +
      `<tr><td>interaction_gamma_reward_corr</td><td>${{fmt(igrcorr)}}</td></tr>` +
      `<tr><td>interaction_gamma_reward_hyper_corr</td><td>${{fmt(igrhcorr)}}</td></tr>` +
      `<tr><td>fusion_success_corr</td><td>${{fmt(fscorr)}}</td></tr>` +
      `<tr><td>lambda_seq_avg</td><td>${{fmt(lst.avg)}}</td></tr>` +
      `<tr><td>lambda_seq_min</td><td>${{fmt(lst.min)}}</td></tr>` +
      `<tr><td>lambda_seq_max</td><td>${{fmt(lst.max)}}</td></tr></tbody>`;

    const ip = (P.panels || {{}}).interaction_patterns || {{}};
    const topEdges = ip.top_edges || [];
    document.getElementById("t25").innerHTML =
      "<thead><tr><th>edge</th><th>count</th><th>success</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + topEdges.map(r => `<tr><td>${{r.edge}}</td><td>${{fmt(r.count)}}</td><td>${{fmt(r.success)}}</td><td>${{fmt(r.success_rate)}}</td></tr>`).join("") + "</tbody>";

    const iem = ip.edge_patch_matrix || {{}};
    const ieKeys = Object.keys(iem).sort();
    const ieCols = Array.from(new Set(ieKeys.flatMap(k => Object.keys(iem[k] || {{}})))).sort();
    const ieHead = "<thead><tr><th>edge</th>" + ieCols.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
    const ieBody = "<tbody>" + ieKeys.map(k => `<tr><td>${{k}}</td>` + ieCols.map(c => `<td>${{(iem[k] || {{}})[c] || 0}}</td>`).join("") + "</tr>").join("") + "</tbody>";
    document.getElementById("t26").innerHTML = ieHead + ieBody;

    const igm = (P.panels || {{}}).interaction_gamma_by_mode || {{}};
    const igmKeys = Object.keys(igm).sort();
    document.getElementById("t27").innerHTML =
      "<thead><tr><th>mode</th><th>gamma_avg</th></tr></thead>" +
      "<tbody>" + igmKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(igm[k])}}</td></tr>`).join("") + "</tbody>";

    const igc = (P.panels || {{}}).interaction_gamma_by_cause || {{}};
    const igcKeys = Object.keys(igc).sort();
    document.getElementById("t28").innerHTML =
      "<thead><tr><th>cause</th><th>gamma_avg</th></tr></thead>" +
      "<tbody>" + igcKeys.map(k => `<tr><td>${{k}}</td><td>${{fmt(igc[k])}}</td></tr>`).join("") + "</tbody>";

    const igt = (P.panels || {{}}).interaction_gamma_timeline || [];
    document.getElementById("t29").innerHTML =
      "<thead><tr><th>bucket</th><th>gamma_avg</th></tr></thead>" +
      "<tbody>" + igt.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.gamma_avg)}}</td></tr>`).join("") + "</tbody>";

    const igxm = (P.panels || {{}}).interaction_gamma_xp_by_mode || {{}};
    const igxc = (P.panels || {{}}).interaction_gamma_xp_by_cause || {{}};
    const igmRows = Object.keys(igxm).sort().map(k =>
      `<tr><td>mode</td><td>${{k}}</td><td>${{fmt(igxm[k].xp)}}</td><td>${{fmt(igxm[k].trials)}}</td><td>${{fmt(igxm[k].alpha)}}</td><td>${{fmt(igxm[k].decay)}}</td></tr>`
    );
    const igcRows = Object.keys(igxc).sort().map(k =>
      `<tr><td>cause</td><td>${{k}}</td><td>${{fmt(igxc[k].xp)}}</td><td>${{fmt(igxc[k].trials)}}</td><td>${{fmt(igxc[k].alpha)}}</td><td>${{fmt(igxc[k].decay)}}</td></tr>`
    );
    document.getElementById("t30").innerHTML =
      "<thead><tr><th>scope</th><th>key</th><th>xp</th><th>trials</th><th>alpha</th><th>decay</th></tr></thead>" +
      "<tbody>" + igmRows.concat(igcRows).join("") + "</tbody>";

    const ighm = (P.panels || {{}}).interaction_gamma_hyper_by_mode || {{}};
    const ighc = (P.panels || {{}}).interaction_gamma_hyper_by_cause || {{}};
    const ighmRows = Object.keys(ighm).sort().map(k =>
      `<tr><td>mode</td><td>${{k}}</td><td>${{fmt(ighm[k].alpha)}}</td><td>${{fmt(ighm[k].decay)}}</td><td>${{fmt(ighm[k].xp_alpha)}}</td><td>${{fmt(ighm[k].xp_decay)}}</td><td>${{fmt(ighm[k].count)}}</td></tr>`
    );
    const ighcRows = Object.keys(ighc).sort().map(k =>
      `<tr><td>cause</td><td>${{k}}</td><td>${{fmt(ighc[k].alpha)}}</td><td>${{fmt(ighc[k].decay)}}</td><td>${{fmt(ighc[k].xp_alpha)}}</td><td>${{fmt(ighc[k].xp_decay)}}</td><td>${{fmt(ighc[k].count)}}</td></tr>`
    );
    document.getElementById("t31").innerHTML =
      "<thead><tr><th>scope</th><th>key</th><th>alpha</th><th>decay</th><th>xp_alpha</th><th>xp_decay</th><th>count</th></tr></thead>" +
      "<tbody>" + ighmRows.concat(ighcRows).join("") + "</tbody>";

    const ight = (P.panels || {{}}).interaction_gamma_hyper_timeline || [];
    document.getElementById("t32").innerHTML =
      "<thead><tr><th>bucket</th><th>alpha_avg</th><th>decay_avg</th></tr></thead>" +
      "<tbody>" + ight.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.alpha_avg)}}</td><td>${{fmt(r.decay_avg)}}</td></tr>`).join("") + "</tbody>";

    const igrm = (P.panels || {{}}).interaction_gamma_reward_by_mode || {{}};
    const igrc = (P.panels || {{}}).interaction_gamma_reward_by_cause || {{}};
    const igrmRows = Object.keys(igrm).sort().map(k =>
      `<tr><td>mode</td><td>${{k}}</td><td>${{fmt(igrm[k].success_gain)}}</td><td>${{fmt(igrm[k].failure_gain)}}</td><td>${{fmt(igrm[k].drift_gain)}}</td><td>${{fmt(igrm[k].violation_gain)}}</td><td>${{fmt(igrm[k].count)}}</td></tr>`
    );
    const igrcRows = Object.keys(igrc).sort().map(k =>
      `<tr><td>cause</td><td>${{k}}</td><td>${{fmt(igrc[k].success_gain)}}</td><td>${{fmt(igrc[k].failure_gain)}}</td><td>${{fmt(igrc[k].drift_gain)}}</td><td>${{fmt(igrc[k].violation_gain)}}</td><td>${{fmt(igrc[k].count)}}</td></tr>`
    );
    document.getElementById("t33").innerHTML =
      "<thead><tr><th>scope</th><th>key</th><th>success_gain</th><th>failure_gain</th><th>drift_gain</th><th>violation_gain</th><th>count</th></tr></thead>" +
      "<tbody>" + igrmRows.concat(igrcRows).join("") + "</tbody>";

    const igrt = (P.panels || {{}}).interaction_gamma_reward_timeline || [];
    document.getElementById("t34").innerHTML =
      "<thead><tr><th>bucket</th><th>success_gain</th><th>failure_gain</th><th>drift_gain</th><th>violation_gain</th></tr></thead>" +
      "<tbody>" + igrt.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.success_gain_avg)}}</td><td>${{fmt(r.failure_gain_avg)}}</td><td>${{fmt(r.drift_gain_avg)}}</td><td>${{fmt(r.violation_gain_avg)}}</td></tr>`).join("") + "</tbody>";

    const igrhm = (P.panels || {{}}).interaction_gamma_reward_hyper_by_mode || {{}};
    const igrhc = (P.panels || {{}}).interaction_gamma_reward_hyper_by_cause || {{}};
    const igrhmRows = Object.keys(igrhm).sort().map(k =>
      `<tr><td>mode</td><td>${{k}}</td><td>${{fmt(igrhm[k].alpha_success)}}</td><td>${{fmt(igrhm[k].decay_success)}}</td><td>${{fmt(igrhm[k].alpha_failure)}}</td><td>${{fmt(igrhm[k].decay_failure)}}</td><td>${{fmt(igrhm[k].alpha_drift)}}</td><td>${{fmt(igrhm[k].decay_drift)}}</td><td>${{fmt(igrhm[k].alpha_violation)}}</td><td>${{fmt(igrhm[k].decay_violation)}}</td></tr>`
    );
    const igrhcRows = Object.keys(igrhc).sort().map(k =>
      `<tr><td>cause</td><td>${{k}}</td><td>${{fmt(igrhc[k].alpha_success)}}</td><td>${{fmt(igrhc[k].decay_success)}}</td><td>${{fmt(igrhc[k].alpha_failure)}}</td><td>${{fmt(igrhc[k].decay_failure)}}</td><td>${{fmt(igrhc[k].alpha_drift)}}</td><td>${{fmt(igrhc[k].decay_drift)}}</td><td>${{fmt(igrhc[k].alpha_violation)}}</td><td>${{fmt(igrhc[k].decay_violation)}}</td></tr>`
    );
    document.getElementById("t35").innerHTML =
      "<thead><tr><th>scope</th><th>key</th><th>a_s</th><th>d_s</th><th>a_f</th><th>d_f</th><th>a_d</th><th>d_d</th><th>a_v</th><th>d_v</th></tr></thead>" +
      "<tbody>" + igrhmRows.concat(igrhcRows).join("") + "</tbody>";

    const igrht = (P.panels || {{}}).interaction_gamma_reward_hyper_timeline || [];
    document.getElementById("t36").innerHTML =
      "<thead><tr><th>bucket</th><th>a_s</th><th>d_s</th><th>a_f</th><th>d_f</th><th>a_d</th><th>d_d</th><th>a_v</th><th>d_v</th></tr></thead>" +
      "<tbody>" + igrht.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.alpha_success_avg)}}</td><td>${{fmt(r.decay_success_avg)}}</td><td>${{fmt(r.alpha_failure_avg)}}</td><td>${{fmt(r.decay_failure_avg)}}</td><td>${{fmt(r.alpha_drift_avg)}}</td><td>${{fmt(r.decay_drift_avg)}}</td><td>${{fmt(r.alpha_violation_avg)}}</td><td>${{fmt(r.decay_violation_avg)}}</td></tr>`).join("") + "</tbody>";

    const ftc = (P.panels || {{}}).fusion_top_combinations || [];
    document.getElementById("t37").innerHTML =
      "<thead><tr><th>combination</th><th>count</th><th>success</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + ftc.map(r => `<tr><td>${{r.combo}}</td><td>${{fmt(r.count)}}</td><td>${{fmt(r.success)}}</td><td>${{fmt(r.success_rate)}}</td></tr>`).join("") + "</tbody>";

    const ftl = (P.panels || {{}}).fusion_timeline || [];
    document.getElementById("t38").innerHTML =
      "<thead><tr><th>bucket</th><th>fusion_prior_avg</th></tr></thead>" +
      "<tbody>" + ftl.map(r => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.fusion_prior_avg)}}</td></tr>`).join("") + "</tbody>";

    const fbm = (P.panels || {{}}).fusion_by_mode || {{}};
    const fbc = (P.panels || {{}}).fusion_by_cause || {{}};
    const fbmRows = Object.keys(fbm).sort().map(k => `<tr><td>mode</td><td>${{k}}</td><td>${{fmt(fbm[k])}}</td></tr>`);
    const fbcRows = Object.keys(fbc).sort().map(k => `<tr><td>cause</td><td>${{k}}</td><td>${{fmt(fbc[k])}}</td></tr>`);
    document.getElementById("t39").innerHTML =
      "<thead><tr><th>scope</th><th>key</th><th>fusion_prior_avg</th></tr></thead>" +
      "<tbody>" + fbmRows.concat(fbcRows).join("") + "</tbody>";

    const fd = (P.panels || {{}}).fusion_drift || {{}};
    document.getElementById("t40").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>fusion_mode_entropy</td><td>${{fmt(fd.fusion_mode_entropy)}}</td></tr>` +
      `<tr><td>fusion_cause_shift</td><td>${{fmt(fd.fusion_cause_shift)}}</td></tr>` +
      `<tr><td>fusion_success_corr_delta</td><td>${{fmt(fd.fusion_success_corr_delta)}}</td></tr>` +
      `<tr><td>needs_rebalance</td><td>${{String(!!fd.needs_rebalance)}}</td></tr>` +
      "</tbody>";

    const fconst = (P.panels || {{}}).fusion_constellation || {{}};
    const fpoints = fconst.points || [];
    document.getElementById("t41").innerHTML =
      "<thead><tr><th>mode</th><th>cause</th><th>terms</th><th>x</th><th>y</th><th>count</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + fpoints.map(r => `<tr><td>${{r.mode}}</td><td>${{r.cause}}</td><td>${{r.terms}}</td><td>${{r.x}}</td><td>${{r.y}}</td><td>${{fmt(r.count)}}</td><td>${{fmt(r.success_rate)}}</td></tr>`).join("") + "</tbody>";

    const fpath = (P.panels || {{}}).fusion_path_timeline || [];
    document.getElementById("t42").innerHTML =
      "<thead><tr><th>bucket</th><th>top_combo</th><th>count</th><th>success_rate</th></tr></thead>" +
      "<tbody>" + fpath.map(r => `<tr><td>${{r.bucket}}</td><td>${{r.top_combo}}</td><td>${{fmt(r.count)}}</td><td>${{fmt(r.success_rate)}}</td></tr>`).join("") + "</tbody>";

    const fcls = (P.panels || {{}}).fusion_clusters || [];
    document.getElementById("t43").innerHTML =
      "<thead><tr><th>cluster_id</th><th>size</th><th>avg_success_rate</th><th>density</th><th>dominant_modes</th><th>dominant_causes</th><th>center</th></tr></thead>" +
      "<tbody>" + fcls.map(r => `<tr><td>${{r.cluster_id}}</td><td>${{fmt(r.size)}}</td><td>${{fmt(r.avg_success_rate)}}</td><td>${{fmt(r.density)}}</td><td>${{(r.dominant_modes || []).join(', ')}}</td><td>${{(r.dominant_causes || []).join(', ')}}</td><td>${{(r.center || []).join(', ')}}</td></tr>`).join("") + "</tbody>";

    const ftr = (P.panels || {{}}).fusion_transitions || [];
    document.getElementById("t44").innerHTML =
      "<thead><tr><th>at</th><th>before</th><th>after</th><th>success_delta</th><th>count_delta</th><th>reason</th></tr></thead>" +
      "<tbody>" + ftr.map(r => `<tr><td>${{r.at}}</td><td>${{r.before}}</td><td>${{r.after}}</td><td>${{fmt(r.success_delta)}}</td><td>${{fmt(r.count_delta)}}</td><td>${{(r.reason || []).join(', ')}}</td></tr>`).join("") + "</tbody>";

    const ftps = (P.panels || {{}}).fusion_transition_prior_stats || {{}};
    document.getElementById("t45").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>count</td><td>${{fmt(ftps.count)}}</td></tr>` +
      `<tr><td>avg</td><td>${{fmt(ftps.avg)}}</td></tr>` +
      `<tr><td>max</td><td>${{fmt(ftps.max)}}</td></tr>` +
      "</tbody>";

    const fss = (P.panels || {{}}).fusion_stability_stats || {{}};
    document.getElementById("t46").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>count</td><td>${{fmt(fss.count)}}</td></tr>` +
      `<tr><td>avg</td><td>${{fmt(fss.avg)}}</td></tr>` +
      `<tr><td>latest</td><td>${{fmt(fss.latest)}}</td></tr>` +
      "</tbody>";

    const fsp = (P.panels || {{}}).fusion_stable_patterns || [];
    document.getElementById("t47").innerHTML =
      "<thead><tr><th>pattern_id</th><th>cluster_ref</th><th>stability_score</th><th>transition_support</th><th>modes</th><th>causes</th></tr></thead>" +
      "<tbody>" + fsp.map(r => `<tr><td>${{r.pattern_id}}</td><td>${{r.cluster_ref}}</td><td>${{fmt(r.stability_score)}}</td><td>${{fmt(r.transition_support)}}</td><td>${{(r.modes || []).join(', ')}}</td><td>${{(r.causes || []).join(', ')}}</td></tr>`).join("") + "</tbody>";

    const fspi = (P.panels || {{}}).fusion_stable_pattern_influence || {{}};
    const tph = fspi.top_pattern_history || [];
    document.getElementById("t48").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>mean_prior</td><td>${{fmt(fspi.mean_prior)}}</td></tr>` +
      `<tr><td>latest_prior</td><td>${{fmt(fspi.latest_prior)}}</td></tr>` +
      `<tr><td>top_pattern_history_count</td><td>${{fmt(tph.length)}}</td></tr>` +
      "</tbody>";

    const fspt = (P.panels || {{}}).fusion_stable_pattern_temporal || {{}};
    const fsptTimeline = fspt.timeline || [];
    document.getElementById("t49").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_temporal_weight</td><td>${{fmt(fspt.avg_temporal_weight)}}</td></tr>` +
      `<tr><td>latest_temporal_weight</td><td>${{fmt(fspt.latest_temporal_weight)}}</td></tr>` +
      `<tr><td>latest_final_prior</td><td>${{fmt(fspt.latest_final_prior)}}</td></tr>` +
      `<tr><td>timeline_count</td><td>${{fmt(fsptTimeline.length)}}</td></tr>` +
      "</tbody>";

    const fspf = (P.panels || {{}}).fusion_stable_pattern_forecast || {{}};
    document.getElementById("t50").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>latest_drift</td><td>${{fmt(fspf.latest_drift)}}</td></tr>` +
      `<tr><td>drift_avg</td><td>${{fmt(fspf.drift_avg)}}</td></tr>` +
      `<tr><td>predicted_stability</td><td>${{fmt(fspf.predicted_stability)}}</td></tr>` +
      `<tr><td>latest_forecast</td><td>${{fmt(fspf.latest_forecast)}}</td></tr>` +
      "</tbody>";

    document.getElementById("t51").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_forecast_prior</td><td>${{fmt(fspf.avg_forecast_prior)}}</td></tr>` +
      `<tr><td>latest_forecast_prior</td><td>${{fmt(fspf.latest_forecast_prior)}}</td></tr>` +
      `<tr><td>forecast_success_corr</td><td>${{fmt(fspf.forecast_success_corr)}}</td></tr>` +
      "</tbody>";

    document.getElementById("t52").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_forecast_prior_raw</td><td>${{fmt(fspf.avg_forecast_prior_raw)}}</td></tr>` +
      `<tr><td>latest_forecast_prior_raw</td><td>${{fmt(fspf.latest_forecast_prior_raw)}}</td></tr>` +
      `<tr><td>avg_forecast_stability</td><td>${{fmt(fspf.avg_forecast_stability)}}</td></tr>` +
      `<tr><td>latest_forecast_stability</td><td>${{fmt(fspf.latest_forecast_stability)}}</td></tr>` +
      `<tr><td>forecast_volatility</td><td>${{fmt(fspf.forecast_volatility)}}</td></tr>` +
      `<tr><td>damping_avg</td><td>${{fmt(fspf.damping_avg)}}</td></tr>` +
      "</tbody>";

    const fgs = (P.panels || {{}}).fusion_global_stability || {{}};
    const fgsDist = fgs.class_distribution || {{}};
    const fgsComp = fgs.components || {{}};
    document.getElementById("t53").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg</td><td>${{fmt(fgs.avg)}}</td></tr>` +
      `<tr><td>latest</td><td>${{fmt(fgs.latest)}}</td></tr>` +
      `<tr><td>latest_class</td><td>${{String(fgs.latest_class || '')}}</td></tr>` +
      `<tr><td>component_fusion</td><td>${{fmt(fgsComp.fusion)}}</td></tr>` +
      `<tr><td>component_temporal</td><td>${{fmt(fgsComp.temporal)}}</td></tr>` +
      `<tr><td>component_drift_inverse</td><td>${{fmt(fgsComp.drift_inverse)}}</td></tr>` +
      `<tr><td>component_forecast</td><td>${{fmt(fgsComp.forecast)}}</td></tr>` +
      `<tr><td>class_distribution</td><td>${{JSON.stringify(fgsDist)}}</td></tr>` +
      "</tbody>";

    const fp = (P.panels || {{}}).fusion_propagation || {{}};
    document.getElementById("t54").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_propagation_bias</td><td>${{fmt(fp.avg_propagation_bias)}}</td></tr>` +
      `<tr><td>latest_propagation_bias</td><td>${{fmt(fp.latest_propagation_bias)}}</td></tr>` +
      `<tr><td>avg_score_after_propagation</td><td>${{fmt(fp.avg_score_after_propagation)}}</td></tr>` +
      `<tr><td>latest_score_after_propagation</td><td>${{fmt(fp.latest_score_after_propagation)}}</td></tr>` +
      `<tr><td>bias_success_corr</td><td>${{fmt(fp.bias_success_corr)}}</td></tr>` +
      "</tbody>";

    const fpd = (P.panels || {{}}).fusion_propagation_distribution || {{}};
    document.getElementById("t55").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_mini_policy_bias</td><td>${{fmt(fpd.avg_mini_policy_bias)}}</td></tr>` +
      `<tr><td>latest_mini_policy_bias</td><td>${{fmt(fpd.latest_mini_policy_bias)}}</td></tr>` +
      `<tr><td>avg_step_policy_bias</td><td>${{fmt(fpd.avg_step_policy_bias)}}</td></tr>` +
      `<tr><td>latest_step_policy_bias</td><td>${{fmt(fpd.latest_step_policy_bias)}}</td></tr>` +
      `<tr><td>avg_mode_bias</td><td>${{fmt(fpd.avg_mode_bias)}}</td></tr>` +
      `<tr><td>latest_mode_bias</td><td>${{fmt(fpd.latest_mode_bias)}}</td></tr>` +
      `<tr><td>avg_score_after_policy_distribution</td><td>${{fmt(fpd.avg_score_after_policy_distribution)}}</td></tr>` +
      `<tr><td>latest_score_after_policy_distribution</td><td>${{fmt(fpd.latest_score_after_policy_distribution)}}</td></tr>` +
      `<tr><td>distribution_success_corr</td><td>${{fmt(fpd.distribution_success_corr)}}</td></tr>` +
      "</tbody>";

    const fpt = (P.panels || {{}}).fusion_propagation_temporal || {{}};
    document.getElementById("t56").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>temporal_weight_avg</td><td>${{fmt(fpt.temporal_weight_avg)}}</td></tr>` +
      `<tr><td>temporal_weight_latest</td><td>${{fmt(fpt.temporal_weight_latest)}}</td></tr>` +
      `<tr><td>avg_mini_policy_bias_final</td><td>${{fmt(fpt.avg_mini_policy_bias_final)}}</td></tr>` +
      `<tr><td>avg_step_policy_bias_final</td><td>${{fmt(fpt.avg_step_policy_bias_final)}}</td></tr>` +
      `<tr><td>avg_mode_policy_bias_final</td><td>${{fmt(fpt.avg_mode_policy_bias_final)}}</td></tr>` +
      `<tr><td>latest_score_after_policy_distribution</td><td>${{fmt(fpt.latest_score_after_policy_distribution)}}</td></tr>` +
      "</tbody>";

    const fpx = (P.panels || {{}}).fusion_propagation_xp || {{}};
    document.getElementById("t57").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_distribution_reward</td><td>${{fmt(fpx.avg_distribution_reward)}}</td></tr>` +
      `<tr><td>avg_distribution_xp</td><td>${{fmt(fpx.avg_distribution_xp)}}</td></tr>` +
      `<tr><td>latest_distribution_xp</td><td>${{fmt(fpx.latest_distribution_xp)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_boost</td><td>${{fmt(fpx.avg_distribution_xp_boost)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_boost</td><td>${{fmt(fpx.latest_distribution_xp_boost)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_alpha</td><td>${{fmt(fpx.avg_distribution_xp_alpha)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_alpha</td><td>${{fmt(fpx.latest_distribution_xp_alpha)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_decay</td><td>${{fmt(fpx.avg_distribution_xp_decay)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_decay</td><td>${{fmt(fpx.latest_distribution_xp_decay)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_adapted</td><td>${{fmt(fpx.avg_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_adapted</td><td>${{fmt(fpx.latest_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>avg_score_after_distribution_xp</td><td>${{fmt(fpx.avg_score_after_distribution_xp)}}</td></tr>` +
      `<tr><td>latest_score_after_distribution_xp</td><td>${{fmt(fpx.latest_score_after_distribution_xp)}}</td></tr>` +
      `<tr><td>avg_score_after_distribution_xp_adapted</td><td>${{fmt(fpx.avg_score_after_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>latest_score_after_distribution_xp_adapted</td><td>${{fmt(fpx.latest_score_after_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>xp_boost_success_corr</td><td>${{fmt(fpx.xp_boost_success_corr)}}</td></tr>` +
      "</tbody>";

    document.getElementById("t58").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_distribution_xp_alpha</td><td>${{fmt(fpx.avg_distribution_xp_alpha)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_alpha</td><td>${{fmt(fpx.latest_distribution_xp_alpha)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_decay</td><td>${{fmt(fpx.avg_distribution_xp_decay)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_decay</td><td>${{fmt(fpx.latest_distribution_xp_decay)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_adapted</td><td>${{fmt(fpx.avg_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_adapted</td><td>${{fmt(fpx.latest_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>avg_score_after_distribution_xp_adapted</td><td>${{fmt(fpx.avg_score_after_distribution_xp_adapted)}}</td></tr>` +
      `<tr><td>latest_score_after_distribution_xp_adapted</td><td>${{fmt(fpx.latest_score_after_distribution_xp_adapted)}}</td></tr>` +
      "</tbody>";

    document.getElementById("t59").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_xp_stability_index</td><td>${{fmt(fpx.avg_xp_stability_index)}}</td></tr>` +
      `<tr><td>latest_xp_stability_index</td><td>${{fmt(fpx.latest_xp_stability_index)}}</td></tr>` +
      `<tr><td>latest_xp_regime</td><td>${{String(fpx.latest_xp_regime || "n/a")}}</td></tr>` +
      `<tr><td>xp_regime_count</td><td>${{JSON.stringify(fpx.xp_regime_count || {{}})}}</td></tr>` +
      `<tr><td>avg_distribution_xp_alpha_gated</td><td>${{fmt(fpx.avg_distribution_xp_alpha_gated)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_alpha_gated</td><td>${{fmt(fpx.latest_distribution_xp_alpha_gated)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_alpha_regime</td><td>${{fmt(fpx.avg_distribution_xp_alpha_regime)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_alpha_regime</td><td>${{fmt(fpx.latest_distribution_xp_alpha_regime)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_decay_gated</td><td>${{fmt(fpx.avg_distribution_xp_decay_gated)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_decay_gated</td><td>${{fmt(fpx.latest_distribution_xp_decay_gated)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_decay_regime</td><td>${{fmt(fpx.avg_distribution_xp_decay_regime)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_decay_regime</td><td>${{fmt(fpx.latest_distribution_xp_decay_regime)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_boost_gated</td><td>${{fmt(fpx.avg_distribution_xp_boost_gated)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_boost_gated</td><td>${{fmt(fpx.latest_distribution_xp_boost_gated)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_boost_regime</td><td>${{fmt(fpx.avg_distribution_xp_boost_regime)}}</td></tr>` +
      `<tr><td>latest_distribution_xp_boost_regime</td><td>${{fmt(fpx.latest_distribution_xp_boost_regime)}}</td></tr>` +
      `<tr><td>avg_score_after_xp_stability_gate</td><td>${{fmt(fpx.avg_score_after_xp_stability_gate)}}</td></tr>` +
      `<tr><td>latest_score_after_xp_stability_gate</td><td>${{fmt(fpx.latest_score_after_xp_stability_gate)}}</td></tr>` +
      `<tr><td>avg_score_after_xp_regime</td><td>${{fmt(fpx.avg_score_after_xp_regime)}}</td></tr>` +
      `<tr><td>latest_score_after_xp_regime</td><td>${{fmt(fpx.latest_score_after_xp_regime)}}</td></tr>` +
      "</tbody>";

    document.getElementById("t60").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>latest_xp_regime</td><td>${{String(fpx.latest_xp_regime || "n/a")}}</td></tr>` +
      `<tr><td>xp_regime_count</td><td>${{JSON.stringify(fpx.xp_regime_count || {{}})}}</td></tr>` +
      `<tr><td>avg_distribution_xp_alpha_regime</td><td>${{fmt(fpx.avg_distribution_xp_alpha_regime)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_decay_regime</td><td>${{fmt(fpx.avg_distribution_xp_decay_regime)}}</td></tr>` +
      `<tr><td>avg_distribution_xp_boost_regime</td><td>${{fmt(fpx.avg_distribution_xp_boost_regime)}}</td></tr>` +
      `<tr><td>latest_score_after_xp_regime</td><td>${{fmt(fpx.latest_score_after_xp_regime)}}</td></tr>` +
      "</tbody>";

    const mp = (P.panels || {{}}).meta_policy_fingerprint || {{}};
    document.getElementById("t61").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>vector_dim</td><td>${{String(mp.vector_dim ?? "n/a")}}</td></tr>` +
      `<tr><td>drift_avg</td><td>${{fmt(mp.drift_avg)}}</td></tr>` +
      `<tr><td>drift_latest</td><td>${{fmt(mp.drift_latest)}}</td></tr>` +
      `<tr><td>regime_counts</td><td>${{JSON.stringify(mp.regime_counts || {{}})}}</td></tr>` +
      `<tr><td>latest_vector</td><td>${{JSON.stringify(mp.latest_vector || [])}}</td></tr>` +
      "</tbody>";

    const mpd = (P.panels || {{}}).meta_policy_drift || {{}};
    document.getElementById("t62").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_drift</td><td>${{fmt(mpd.avg_drift)}}</td></tr>` +
      `<tr><td>latest_drift</td><td>${{fmt(mpd.latest_drift)}}</td></tr>` +
      `<tr><td>avg_accel</td><td>${{fmt(mpd.avg_accel)}}</td></tr>` +
      `<tr><td>latest_accel</td><td>${{fmt(mpd.latest_accel)}}</td></tr>` +
      `<tr><td>avg_stability_score</td><td>${{fmt(mpd.avg_stability_score)}}</td></tr>` +
      `<tr><td>latest_stability_score</td><td>${{fmt(mpd.latest_stability_score)}}</td></tr>` +
      `<tr><td>regime_histogram</td><td>${{JSON.stringify(mpd.regime_histogram || {{}})}}</td></tr>` +
      "</tbody>";

    const mpt = (P.panels || {{}}).meta_policy_transition || {{}};
    document.getElementById("t63").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>total_transition_points</td><td>${{String(mpt.total_transition_points ?? 0)}}</td></tr>` +
      `<tr><td>transition_type_frequency</td><td>${{JSON.stringify(mpt.transition_type_frequency || {{}})}}</td></tr>` +
      `<tr><td>latest_phase</td><td>${{String(mpt.latest_phase || "n/a")}}</td></tr>` +
      `<tr><td>phase_histogram</td><td>${{JSON.stringify(mpt.phase_histogram || {{}})}}</td></tr>` +
      `<tr><td>phase_transition_matrix</td><td>${{JSON.stringify(mpt.phase_transition_matrix || {{}})}}</td></tr>` +
      `<tr><td>transition_rate_avg</td><td>${{fmt(mpt.transition_rate_avg)}}</td></tr>` +
      `<tr><td>avg_transition_strength</td><td>${{fmt(mpt.avg_transition_strength)}}</td></tr>` +
      "</tbody>";

    const mpf = (P.panels || {{}}).meta_policy_forecast || {{}};
    document.getElementById("t64").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_stability_index</td><td>${{fmt(mpf.avg_stability_index)}}</td></tr>` +
      `<tr><td>latest_stability_index</td><td>${{fmt(mpf.latest_stability_index)}}</td></tr>` +
      `<tr><td>avg_next_transition_prob</td><td>${{fmt(mpf.avg_next_transition_prob)}}</td></tr>` +
      `<tr><td>latest_next_transition_prob</td><td>${{fmt(mpf.latest_next_transition_prob)}}</td></tr>` +
      `<tr><td>avg_forecast_horizon</td><td>${{fmt(mpf.avg_forecast_horizon)}}</td></tr>` +
      `<tr><td>latest_forecast_horizon</td><td>${{fmt(mpf.latest_forecast_horizon)}}</td></tr>` +
      `<tr><td>avg_global_forecast_score</td><td>${{fmt(mpf.avg_global_forecast_score)}}</td></tr>` +
      `<tr><td>latest_global_forecast_score</td><td>${{fmt(mpf.latest_global_forecast_score)}}</td></tr>` +
      `<tr><td>forecast_type_distribution</td><td>${{JSON.stringify(mpf.forecast_type_distribution || {{}})}}</td></tr>` +
      `<tr><td>driver_distribution</td><td>${{JSON.stringify(mpf.driver_distribution || {{}})}}</td></tr>` +
      `<tr><td>forecast_success_corr</td><td>${{fmt(mpf.forecast_success_corr)}}</td></tr>` +
      "</tbody>";

    const mpi = (P.panels || {{}}).meta_policy_influence || {{}};
    document.getElementById("t65").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>influence_raw_avg</td><td>${{fmt(mpi.influence_raw_avg)}}</td></tr>` +
      `<tr><td>influence_scale_avg</td><td>${{fmt(mpi.influence_scale_avg)}}</td></tr>` +
      `<tr><td>influence_avg</td><td>${{fmt(mpi.influence_avg)}}</td></tr>` +
      `<tr><td>influence_latest</td><td>${{fmt(mpi.influence_latest)}}</td></tr>` +
      `<tr><td>score_after_influence_avg</td><td>${{fmt(mpi.score_after_influence_avg)}}</td></tr>` +
      `<tr><td>score_after_influence_latest</td><td>${{fmt(mpi.score_after_influence_latest)}}</td></tr>` +
      `<tr><td>distribution_avg</td><td>${{JSON.stringify(mpi.distribution_avg || {{}})}}</td></tr>` +
      `<tr><td>influence_success_corr</td><td>${{fmt(mpi.influence_success_corr)}}</td></tr>` +
      "</tbody>";

    const mpc = (P.panels || {{}}).meta_policy_cross_influence || {{}};
    document.getElementById("t66").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>raw_avg</td><td>${{fmt(mpc.raw_avg)}}</td></tr>` +
      `<tr><td>gated_avg</td><td>${{fmt(mpc.gated_avg)}}</td></tr>` +
      `<tr><td>gated_latest</td><td>${{fmt(mpc.gated_latest)}}</td></tr>` +
      `<tr><td>xp_alpha_avg</td><td>${{fmt(mpc.xp_alpha_avg)}}</td></tr>` +
      `<tr><td>xp_decay_avg</td><td>${{fmt(mpc.xp_decay_avg)}}</td></tr>` +
      `<tr><td>xp_boost_avg</td><td>${{fmt(mpc.xp_boost_avg)}}</td></tr>` +
      `<tr><td>score_after_cross_avg</td><td>${{fmt(mpc.score_after_cross_avg)}}</td></tr>` +
      `<tr><td>cross_success_corr</td><td>${{fmt(mpc.cross_success_corr)}}</td></tr>` +
      "</tbody>";

    const mpm = (P.panels || {{}}).meta_policy_mode_influence || {{}};
    document.getElementById("t67").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>mode_bias_avg</td><td>${{fmt(mpm.mode_bias_avg)}}</td></tr>` +
      `<tr><td>mode_bias_latest</td><td>${{fmt(mpm.mode_bias_latest)}}</td></tr>` +
      `<tr><td>score_after_mode_avg</td><td>${{fmt(mpm.score_after_mode_avg)}}</td></tr>` +
      `<tr><td>mode_switch_histogram</td><td>${{JSON.stringify(mpm.mode_switch_histogram || {{}})}}</td></tr>` +
      `<tr><td>mode_bias_success_corr</td><td>${{fmt(mpm.mode_bias_success_corr)}}</td></tr>` +
      "</tbody>";

    const mpc2 = (P.panels || {{}}).meta_policy_coherence || {{}};
    document.getElementById("t68").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>coherence_score_avg</td><td>${{fmt(mpc2.coherence_score_avg)}}</td></tr>` +
      `<tr><td>coherence_score_latest</td><td>${{fmt(mpc2.coherence_score_latest)}}</td></tr>` +
      `<tr><td>coherence_influence_avg</td><td>${{fmt(mpc2.coherence_influence_avg)}}</td></tr>` +
      `<tr><td>coherence_influence_latest</td><td>${{fmt(mpc2.coherence_influence_latest)}}</td></tr>` +
      `<tr><td>score_after_coherence_avg</td><td>${{fmt(mpc2.score_after_coherence_avg)}}</td></tr>` +
      `<tr><td>score_after_coherence_latest</td><td>${{fmt(mpc2.score_after_coherence_latest)}}</td></tr>` +
      `<tr><td>coherence_state_histogram</td><td>${{JSON.stringify(mpc2.coherence_state_histogram || {{}})}}</td></tr>` +
      `<tr><td>self_audit_state_histogram</td><td>${{JSON.stringify(mpc2.self_audit_state_histogram || {{}})}}</td></tr>` +
      `<tr><td>coherence_success_corr</td><td>${{fmt(mpc2.coherence_success_corr)}}</td></tr>` +
      "</tbody>";

    document.getElementById("t69").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>mode_bias_v0_9_avg</td><td>${{fmt(mpm.mode_bias_v0_9_avg)}}</td></tr>` +
      `<tr><td>mode_bias_v0_9_latest</td><td>${{fmt(mpm.mode_bias_v0_9_latest)}}</td></tr>` +
      `<tr><td>mode_bias_coherence_avg</td><td>${{fmt(mpm.mode_bias_coherence_avg)}}</td></tr>` +
      `<tr><td>mode_bias_self_audit_avg</td><td>${{fmt(mpm.mode_bias_self_audit_avg)}}</td></tr>` +
      `<tr><td>score_after_mode_v0_9_avg</td><td>${{fmt(mpm.score_after_mode_v0_9_avg)}}</td></tr>` +
      `<tr><td>mode_switch_histogram_v0_9</td><td>${{JSON.stringify(mpm.mode_switch_histogram_v0_9 || {{}})}}</td></tr>` +
      `<tr><td>coherence_state_histogram</td><td>${{JSON.stringify(mpm.coherence_state_histogram || {{}})}}</td></tr>` +
      `<tr><td>self_audit_state_histogram</td><td>${{JSON.stringify(mpm.self_audit_state_histogram || {{}})}}</td></tr>` +
      `<tr><td>mode_bias_v0_9_success_corr</td><td>${{fmt(mpm.mode_bias_v0_9_success_corr)}}</td></tr>` +
      "</tbody>";

    const mpo = (P.panels || {{}}).meta_policy_optimizer || {{}};
    document.getElementById("t70").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_loss</td><td>${{fmt(mpo.avg_loss)}}</td></tr>` +
      `<tr><td>latest_loss</td><td>${{fmt(mpo.latest_loss)}}</td></tr>` +
      `<tr><td>avg_update_norm</td><td>${{fmt(mpo.avg_update_norm)}}</td></tr>` +
      `<tr><td>latest_update_norm</td><td>${{fmt(mpo.latest_update_norm)}}</td></tr>` +
      `<tr><td>avg_param_norm</td><td>${{fmt(mpo.avg_param_norm)}}</td></tr>` +
      `<tr><td>latest_param_norm</td><td>${{fmt(mpo.latest_param_norm)}}</td></tr>` +
      `<tr><td>avg_score_after_optimizer</td><td>${{fmt(mpo.avg_score_after_optimizer)}}</td></tr>` +
      `<tr><td>latest_score_after_optimizer</td><td>${{fmt(mpo.latest_score_after_optimizer)}}</td></tr>` +
      `<tr><td>loss_success_corr</td><td>${{fmt(mpo.loss_success_corr)}}</td></tr>` +
      "</tbody>";

    const mos = (P.panels || {{}}).optimizer_stability || {{}};
    document.getElementById("t71").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_smoothed_grad_norm</td><td>${{fmt(mos.avg_smoothed_grad_norm)}}</td></tr>` +
      `<tr><td>latest_smoothed_grad_norm</td><td>${{fmt(mos.latest_smoothed_grad_norm)}}</td></tr>` +
      `<tr><td>avg_smoothed_update_norm</td><td>${{fmt(mos.avg_smoothed_update_norm)}}</td></tr>` +
      `<tr><td>latest_smoothed_update_norm</td><td>${{fmt(mos.latest_smoothed_update_norm)}}</td></tr>` +
      `<tr><td>avg_smoothed_param_norm</td><td>${{fmt(mos.avg_smoothed_param_norm)}}</td></tr>` +
      `<tr><td>latest_smoothed_param_norm</td><td>${{fmt(mos.latest_smoothed_param_norm)}}</td></tr>` +
      `<tr><td>avg_effective_lr</td><td>${{fmt(mos.avg_effective_lr)}}</td></tr>` +
      `<tr><td>latest_effective_lr</td><td>${{fmt(mos.latest_effective_lr)}}</td></tr>` +
      `<tr><td>avg_coherence_correction_mag</td><td>${{fmt(mos.avg_coherence_correction_mag)}}</td></tr>` +
      `<tr><td>latest_coherence_correction_mag</td><td>${{fmt(mos.latest_coherence_correction_mag)}}</td></tr>` +
      `<tr><td>avg_score_after_optimizer_v1_1</td><td>${{fmt(mos.avg_score_after_optimizer_v1_1)}}</td></tr>` +
      `<tr><td>latest_score_after_optimizer_v1_1</td><td>${{fmt(mos.latest_score_after_optimizer_v1_1)}}</td></tr>` +
      `<tr><td>optimizer_stability_state_histogram</td><td>${{JSON.stringify(mos.optimizer_stability_state_histogram || {{}})}}</td></tr>` +
      "</tbody>";

    const moc = (P.panels || {{}}).optimizer_coupling || {{}};
    document.getElementById("t72").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>mode_histogram_v1_2</td><td>${{JSON.stringify(moc.mode_histogram_v1_2 || {{}})}}</td></tr>` +
      `<tr><td>avg_direction_bias_v1_2</td><td>${{fmt(moc.avg_direction_bias_v1_2)}}</td></tr>` +
      `<tr><td>latest_direction_bias_v1_2</td><td>${{fmt(moc.latest_direction_bias_v1_2)}}</td></tr>` +
      `<tr><td>avg_coupling_effect_v1_2</td><td>${{fmt(moc.avg_coupling_effect_v1_2)}}</td></tr>` +
      `<tr><td>latest_coupling_effect_v1_2</td><td>${{fmt(moc.latest_coupling_effect_v1_2)}}</td></tr>` +
      `<tr><td>avg_score_after_optimizer_v1_2</td><td>${{fmt(moc.avg_score_after_optimizer_v1_2)}}</td></tr>` +
      `<tr><td>latest_score_after_optimizer_v1_2</td><td>${{fmt(moc.latest_score_after_optimizer_v1_2)}}</td></tr>` +
      `<tr><td>avg_meta_policy_stability_feedback_v1_2</td><td>${{fmt(moc.avg_meta_policy_stability_feedback_v1_2)}}</td></tr>` +
      `<tr><td>latest_meta_policy_stability_feedback_v1_2</td><td>${{fmt(moc.latest_meta_policy_stability_feedback_v1_2)}}</td></tr>` +
      `<tr><td>coupling_success_corr_v1_2</td><td>${{fmt(moc.coupling_success_corr_v1_2)}}</td></tr>` +
      "</tbody>";

    const mpcv = (P.panels || {{}}).meta_policy_convergence || {{}};
    document.getElementById("t73").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_meta_policy_convergence_index</td><td>${{fmt(mpcv.avg_meta_policy_convergence_index)}}</td></tr>` +
      `<tr><td>latest_meta_policy_convergence_index</td><td>${{fmt(mpcv.latest_meta_policy_convergence_index)}}</td></tr>` +
      `<tr><td>avg_optimizer_convergence_correction</td><td>${{fmt(mpcv.avg_optimizer_convergence_correction)}}</td></tr>` +
      `<tr><td>latest_optimizer_convergence_correction</td><td>${{fmt(mpcv.latest_optimizer_convergence_correction)}}</td></tr>` +
      `<tr><td>avg_score_after_optimizer_v1_3</td><td>${{fmt(mpcv.avg_score_after_optimizer_v1_3)}}</td></tr>` +
      `<tr><td>latest_score_after_optimizer_v1_3</td><td>${{fmt(mpcv.latest_score_after_optimizer_v1_3)}}</td></tr>` +
      `<tr><td>meta_policy_convergence_class_histogram</td><td>${{JSON.stringify(mpcv.meta_policy_convergence_class_histogram || {{}})}}</td></tr>` +
      `<tr><td>convergence_success_corr</td><td>${{fmt(mpcv.convergence_success_corr)}}</td></tr>` +
      "</tbody>";

    const etl = (P.panels || {{}}).evolution_trigger_learning || {{}};
    document.getElementById("t75").innerHTML =
      "<thead><tr><th>metric</th><th>value</th></tr></thead>" +
      "<tbody>" +
      `<tr><td>avg_evolution_reward</td><td>${{fmt(etl.avg_evolution_reward)}}</td></tr>` +
      `<tr><td>latest_evolution_reward</td><td>${{fmt(etl.latest_evolution_reward)}}</td></tr>` +
      `<tr><td>avg_evolution_trigger_xp</td><td>${{fmt(etl.avg_evolution_trigger_xp)}}</td></tr>` +
      `<tr><td>latest_evolution_trigger_xp</td><td>${{fmt(etl.latest_evolution_trigger_xp)}}</td></tr>` +
      `<tr><td>avg_evolution_trigger_raw</td><td>${{fmt(etl.avg_evolution_trigger_raw)}}</td></tr>` +
      `<tr><td>latest_evolution_trigger_raw</td><td>${{fmt(etl.latest_evolution_trigger_raw)}}</td></tr>` +
      `<tr><td>avg_evolution_trigger_adjustment</td><td>${{fmt(etl.avg_evolution_trigger_adjustment)}}</td></tr>` +
      `<tr><td>latest_evolution_trigger_adjustment</td><td>${{fmt(etl.latest_evolution_trigger_adjustment)}}</td></tr>` +
      `<tr><td>avg_evolution_trigger_final</td><td>${{fmt(etl.avg_evolution_trigger_final)}}</td></tr>` +
      `<tr><td>latest_evolution_trigger_final</td><td>${{fmt(etl.latest_evolution_trigger_final)}}</td></tr>` +
      `<tr><td>avg_score_after_evolution_trigger_learning</td><td>${{fmt(etl.avg_score_after_evolution_trigger_learning)}}</td></tr>` +
      `<tr><td>latest_score_after_evolution_trigger_learning</td><td>${{fmt(etl.latest_score_after_evolution_trigger_learning)}}</td></tr>` +
      `<tr><td>evolution_trigger_success_corr</td><td>${{fmt(etl.evolution_trigger_success_corr)}}</td></tr>` +
      "</tbody>";
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build StepFiller learning dashboard.")
    parser.add_argument("--input", action="append", default=[], help="Input file/dir. Can repeat.")
    parser.add_argument("--log-root", default="nostall_os/parallel_logs", help="Root to scan for step_logic_metrics_*.jsonl")
    parser.add_argument("--bucket", choices=["day", "hour"], default="day", help="Time bucket")
    parser.add_argument("--xp-path", default="nostall_os/state/step_patch_strategy_xp.json", help="Patch strategy XP state path")
    parser.add_argument("--lambda-xp-path", default="nostall_os/state/lambda_seq_xp.json", help="Lambda sequence XP state path")
    parser.add_argument("--beta-xp-path", default="nostall_os/state/beta_seq_xp.json", help="Beta sequence XP state path")
    parser.add_argument("--beta-meta-path", default="nostall_os/state/beta_seq_meta.json", help="Beta sequence meta state path")
    parser.add_argument("--beta-hyper-path", default="nostall_os/state/beta_seq_hyper_xp.json", help="Beta sequence hyper-meta state path")
    parser.add_argument("--interaction-gamma-xp-path", default="nostall_os/state/interaction_gamma_xp.json", help="Interaction gamma XP state path")
    parser.add_argument("--interaction-gamma-hyper-path", default="nostall_os/state/interaction_gamma_hyper_xp.json", help="Interaction gamma hyper-meta state path")
    parser.add_argument("--interaction-gamma-reward-meta-path", default="nostall_os/state/interaction_gamma_reward_meta.json", help="Interaction gamma reward-meta state path")
    parser.add_argument("--interaction-gamma-reward-hyper-path", default="nostall_os/state/interaction_gamma_reward_hyper.json", help="Interaction gamma reward-hyper state path")
    parser.add_argument("--out-html", default="no_stall/dashboard/step_learning_dashboard.html")
    parser.add_argument("--out-json", default="no_stall/dashboard/step_learning_dashboard.json")
    args = parser.parse_args()

    files = resolve_inputs(args.input, args.log_root)
    rows = collect_records(files)
    seq_rows = collect_sequence_records(files)
    interaction_rows = collect_interaction_records(files)
    payload = build_payload(
        rows,
        sequence_records=seq_rows,
        interaction_records=interaction_rows,
        bucket_type=args.bucket,
        xp_path=args.xp_path,
        lambda_xp_path=args.lambda_xp_path,
        beta_xp_path=args.beta_xp_path,
        beta_meta_path=args.beta_meta_path,
        beta_hyper_path=args.beta_hyper_path,
        interaction_gamma_xp_path=args.interaction_gamma_xp_path,
        interaction_gamma_hyper_path=args.interaction_gamma_hyper_path,
        interaction_gamma_reward_meta_path=args.interaction_gamma_reward_meta_path,
        interaction_gamma_reward_hyper_path=args.interaction_gamma_reward_hyper_path,
    )

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_html = Path(args.out_html)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload), encoding="utf-8")

    print(f"record_count={payload['record_count']}")
    print(f"out_json={out_json}")
    print(f"out_html={out_html}")


if __name__ == "__main__":
    main()
