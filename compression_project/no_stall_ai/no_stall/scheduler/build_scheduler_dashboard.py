from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_STATUS_PATH = Path("no_stall/scheduler/scheduler_status.json")
DEFAULT_HEAL_PATH = Path("no_stall/scheduler/scheduler_heal_result.json")
DEFAULT_PLAN_PATH = Path("no_stall/scheduler/scheduler_plan.json")
DEFAULT_APPLY_PATH = Path("no_stall/scheduler/scheduler_apply_result.json")
DEFAULT_HISTORY_PATH = Path("no_stall/scheduler/scheduler_history.jsonl")
DEFAULT_MINI_TRACE_PATH = Path("no_stall/scheduler/mini_decision_trace.jsonl")
DEFAULT_MINI_TRACE_HEALTH_PATH = Path("no_stall/scheduler/mini_trace_health.json")
DEFAULT_MINI_FEEDBACK_PATH = Path("no_stall/scheduler/mini_feedback_report.json")
DEFAULT_EVOLUTION_CONTROL_PATH = Path("no_stall/scheduler/evolution_control_decision.json")
DEFAULT_CAUSAL_CREDIT_LOG_PATH = Path("no_stall/scheduler/causal_credit_log.jsonl")
DEFAULT_CAUSAL_EVOLUTION_LOG_PATH = Path("no_stall/scheduler/causal_evolution_log.jsonl")
DEFAULT_PARALLEL_DECISION_V02_PATH = Path("no_stall/parallel_decision/output/decision_plan_v02.json")
DEFAULT_PARALLEL_DECISION_V03_PATH = Path("no_stall/parallel_decision/output/decision_plan_v03.json")
DEFAULT_PARALLEL_DECISION_V05_PATH = Path("no_stall/parallel_decision/output/decision_plan_v05.json")
DEFAULT_PARALLEL_DECISION_EQUILIBRIUM_V06_PATH = Path(
    "no_stall/parallel_decision/output/decision_equilibrium_v06.json"
)
DEFAULT_PARALLEL_DECISION_HISTORY_PATH = Path("no_stall/parallel_decision/output/parallel_decision_history_v01.jsonl")
DEFAULT_GITHUB_SYNC_RESULT_PATH = Path("no_stall/parallel_decision/output/github_sync_result_v01.json")
DEFAULT_GITHUB_SYNC_HISTORY_PATH = Path("no_stall/github/state/github_sync_history.jsonl")
DEFAULT_CONVERGENCE_TRACE_PATH = Path("no_stall/reasoning/output/convergence_trace_v01.json")
DEFAULT_CONVERGENCE_TRACE_HISTORY_PATH = Path("no_stall/reasoning/output/convergence_trace_history_v01.jsonl")
DEFAULT_CONVERGENCE_ANOMALY_PATH = Path("no_stall/reasoning/output/convergence_anomaly_v03.json")
DEFAULT_CONVERGENCE_DRIFT_FORECAST_PATH = Path("no_stall/reasoning/output/convergence_drift_forecast_v04.json")
DEFAULT_CONVERGENCE_DRIFT_HISTORY_PATH = Path("no_stall/reasoning/output/convergence_drift_history_v04.jsonl")
DEFAULT_CONVERGENCE_SELF_HEAL_PATH = Path("no_stall/reasoning/output/convergence_self_heal_v06.json")
DEFAULT_CONVERGENCE_SELF_HEAL_APPLIED_PATH = Path("no_stall/reasoning/output/convergence_self_heal_applied_v061.json")
DEFAULT_CONVERGENCE_SELF_HEAL_OUTCOME_PATH = Path("no_stall/reasoning/output/convergence_self_heal_outcome_v062.json")
DEFAULT_CONVERGENCE_SELF_HEAL_POLICY_PATH = Path("no_stall/reasoning/output/convergence_self_heal_policy_v063.json")
DEFAULT_CONVERGENCE_PARALLEL_CIV_INSIGHT_PATH = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_v21.json"
)
DEFAULT_CONVERGENCE_PARALLEL_CIV_INSIGHT_TREND_PATH = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_insight_trend_v211.json"
)
DEFAULT_CONVERGENCE_PARALLEL_MULTI_COMPARE_PATH = Path(
    "no_stall/reasoning/output/convergence_parallel_multi_compare_v22.json"
)
DEFAULT_CONVERGENCE_PARALLEL_CIV_GENE_PATH = Path(
    "no_stall/reasoning/output/convergence_parallel_civilization_gene_v23.json"
)
DEFAULT_GENE_THRESHOLD_PATH = Path("no_stall/reasoning/config/gene_thresholds_v231.json")
DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH = Path("no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl")
DEFAULT_SCHEDULER_ALERTS_PATH = Path("no_stall/scheduler/scheduler_alerts.json")
DEFAULT_SCHEDULER_ALERTS_HISTORY_PATH = Path("no_stall/scheduler/scheduler_alerts.jsonl")
DEFAULT_HISTORY_VALIDATOR_REPORT_PATH = Path("no_stall/scheduler/history_validator_report.json")
DEFAULT_ALERT_PRECISION_SUMMARY_PATH = Path("no_stall/scheduler/alert_precision_summary.json")
DEFAULT_AUTO_THRESHOLDS_PATH = Path("no_stall/scheduler/auto_thresholds_v201.json")
DEFAULT_AUTO_THRESHOLD_REPORT_PATH = Path("no_stall/scheduler/auto_threshold_tuning_report_v201.json")
DEFAULT_CIVILIZATION_LOOP_RESULT_PATH = Path("no_stall/loop/loop_result_v01.json")
DEFAULT_SNAPSHOT_STORE_DIR = Path("no_stall/snapshots")
DEFAULT_OUTPUT_HTML = Path("no_stall/scheduler/scheduler_dashboard.html")
DEFAULT_WEIGHT_KEYS = (
    "drift_variance",
    "match_rate",
    "role_ratio_diff",
    "revision_recent",
    "failure_count_recent",
)
DEFAULT_GENE_THRESHOLDS = {
    "neutral_epsilon": 0.005,
    "combo_threshold": 0.01,
    "heavy_threshold": 0.02,
}


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _load_gene_thresholds(path: Path | None) -> Dict[str, float]:
    out = {k: float(v) for k, v in DEFAULT_GENE_THRESHOLDS.items()}
    if path is None:
        return out
    cfg = _read_json(path)
    if not cfg:
        return out
    for k in out.keys():
        if k in cfg:
            out[k] = _to_float(cfg.get(k), out[k])
    if out["neutral_epsilon"] < 0.0:
        out["neutral_epsilon"] = DEFAULT_GENE_THRESHOLDS["neutral_epsilon"]
    if out["combo_threshold"] < 0.0:
        out["combo_threshold"] = DEFAULT_GENE_THRESHOLDS["combo_threshold"]
    if out["heavy_threshold"] < 0.0:
        out["heavy_threshold"] = DEFAULT_GENE_THRESHOLDS["heavy_threshold"]
    return out


def _to_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    except OSError:
        return []
    return rows


def _load_snapshot_sync_meta(
    snapshot_store_dir: Path,
    github_sync_result_json: Path,
) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "latest_snapshot_id": "-",
        "generation_count": 0,
        "latest_commit_hash": "-",
        "latest_commit_message": "(none)",
        "latest_sync_status": "unknown",
    }
    dirs: List[Path] = []
    if snapshot_store_dir.exists():
        dirs = [p for p in snapshot_store_dir.iterdir() if p.is_dir()]
        if dirs:
            latest = max(dirs, key=lambda p: p.stat().st_mtime)
            out["latest_snapshot_id"] = latest.name
            out["generation_count"] = len(dirs)

    sync = _read_json(github_sync_result_json)
    if sync:
        status = str(sync.get("status", "unknown"))
        out["latest_sync_status"] = status
        commit = str(sync.get("commit", "")).strip()
        if commit:
            out["latest_commit_hash"] = commit[:7]
        message = str(sync.get("commit_message", "")).strip()
        if message:
            out["latest_commit_message"] = message
        elif status == "no_changes":
            out["latest_commit_message"] = "(no commit)"
        elif status == "skipped":
            out["latest_commit_message"] = "(skipped)"
        elif status == "unknown":
            out["latest_commit_message"] = "(unknown)"
        snap_dir = str(sync.get("snapshot_dir", "")).strip()
        if snap_dir:
            out["latest_snapshot_id"] = Path(snap_dir).name
    return out


def _build_github_sync_trend(rows: List[Dict[str, Any]], days: int = 7) -> Dict[str, List[Any]]:
    score_map = {
        "pushed": 1.0,
        "no_changes": 0.7,
        "skipped": 0.3,
        "dry_run": 0.3,
        "unknown": 0.0,
    }
    recent = rows[-days:]
    out = {"labels": [], "values": [], "statuses": []}
    for r in recent:
        if not isinstance(r, dict):
            continue
        ts = str(r.get("timestamp", ""))
        label = ts[5:10] if len(ts) >= 10 else ts
        status = str(r.get("status", "unknown"))
        out["labels"].append(label)
        out["statuses"].append(status)
        out["values"].append(_to_float(score_map.get(status, 0.0), 0.0))
    return out


def _build_parallel_integration_trend(rows: List[Dict[str, Any]], days: int = 7) -> Dict[str, List[Any]]:
    recent = [r for r in rows if isinstance(r, dict)][-days:]
    out: Dict[str, List[Any]] = {
        "labels": [],
        "integration_merges": [],
        "pre_group_count": [],
        "group_count": [],
        "centroid_distance_mean_avg": [],
        "centroid_distance_std_avg": [],
        "compression_delta": [],
    }
    for r in recent:
        ts = str(r.get("timestamp", ""))
        label = ts[5:10] if len(ts) >= 10 else ts
        pre = _to_int(r.get("pre_group_count", 0), 0)
        post = _to_int(r.get("group_count", 0), 0)
        out["labels"].append(label)
        out["integration_merges"].append(_to_int(r.get("integration_merges", 0), 0))
        out["pre_group_count"].append(pre)
        out["group_count"].append(post)
        out["centroid_distance_mean_avg"].append(_to_float(r.get("centroid_distance_mean_avg", 0.0), 0.0))
        out["centroid_distance_std_avg"].append(_to_float(r.get("centroid_distance_std_avg", 0.0), 0.0))
        out["compression_delta"].append(pre - post)
    return out


def _build_github_sync_heatmap_cells(trend: Dict[str, List[Any]]) -> str:
    labels = trend.get("labels", []) if isinstance(trend.get("labels"), list) else []
    statuses = trend.get("statuses", []) if isinstance(trend.get("statuses"), list) else []
    n = min(len(labels), len(statuses))
    if n == 0:
        return "<div class='sync-heat-cell sync-heat-unknown' title='no data'></div>"

    cls_map = {
        "pushed": "sync-heat-pushed",
        "no_changes": "sync-heat-nochanges",
        "skipped": "sync-heat-skipped",
        "dry_run": "sync-heat-skipped",
        "unknown": "sync-heat-unknown",
    }
    cells: List[str] = []
    for i in range(n):
        st = str(statuses[i])
        day = str(labels[i])
        cls = cls_map.get(st, "sync-heat-unknown")
        title = f"{day}: {st}"
        cells.append(f"<div class='sync-heat-cell {cls}' title='{title}'></div>")
    return "".join(cells)


def _civilization_heat_class(phase: str, sync_status: str) -> str:
    p = str(phase or "unknown")
    s = str(sync_status or "unknown")
    if s in ("skipped", "dry_run", "unknown"):
        if p == "stable":
            return "civ-heat-stable-skipped"
        if p == "converging":
            return "civ-heat-converging-skipped"
        if p == "exploring":
            return "civ-heat-exploring-skipped"
        return "civ-heat-unknown"
    if s == "no_changes":
        if p == "stable":
            return "civ-heat-stable-nochanges"
        if p == "converging":
            return "civ-heat-converging-nochanges"
        if p == "exploring":
            return "civ-heat-exploring-nochanges"
        return "civ-heat-unknown"
    # pushed and fallback
    if p == "stable":
        return "civ-heat-stable-pushed"
    if p == "converging":
        return "civ-heat-converging-pushed"
    if p == "exploring":
        return "civ-heat-exploring-pushed"
    return "civ-heat-unknown"


def _build_civilization_heatmap_cells(
    sync_rows: List[Dict[str, Any]],
    snapshot_store_dir: Path,
    days: int = 7,
) -> str:
    recent = [r for r in sync_rows if isinstance(r, dict)][-days:]
    if not recent:
        return "<div class='civ-heat-cell civ-heat-unknown' title='no data'></div>"
    cells: List[str] = []
    for r in recent:
        ts = str(r.get("timestamp", ""))
        day = ts[5:10] if len(ts) >= 10 else ts
        sync_status = str(r.get("status", "unknown"))
        snapshot_id = str(r.get("snapshot_id", "")).strip()
        phase = "unknown"
        if snapshot_id:
            meta = _read_json(snapshot_store_dir / snapshot_id / "metadata.json")
            phase = str(meta.get("phase", "unknown"))
        cls = _civilization_heat_class(phase, sync_status)
        title = f"{day}: phase={phase} / sync={sync_status}"
        cells.append(f"<div class='civ-heat-cell {cls}' title='{title}'></div>")
    return "".join(cells)


def _build_civilization_calendar_cells(
    sync_rows: List[Dict[str, Any]],
    snapshot_store_dir: Path,
    days: int = 30,
) -> str:
    recent = [r for r in sync_rows if isinstance(r, dict)][-days:]
    if not recent:
        return "<div class='civ-cal-cell civ-heat-unknown' title='no data'></div>"
    cells: List[str] = []
    for r in recent:
        ts = str(r.get("timestamp", ""))
        date_full = ts[:10] if len(ts) >= 10 else ts
        sync_status = str(r.get("status", "unknown"))
        snapshot_id = str(r.get("snapshot_id", "")).strip()
        phase = "unknown"
        if snapshot_id:
            meta = _read_json(snapshot_store_dir / snapshot_id / "metadata.json")
            phase = str(meta.get("phase", "unknown"))
        cls = _civilization_heat_class(phase, sync_status)
        title = f"{date_full} / phase={phase} / sync={sync_status}"
        cells.append(f"<div class='civ-cal-cell {cls}' title='{title}'></div>")
    return "".join(cells)


def _normalize_convergence_trace(trace_json: Dict[str, Any]) -> Dict[str, Any]:
    rows_in = trace_json.get("iterations", [])
    rows: List[Dict[str, Any]] = []
    if isinstance(rows_in, list):
        for i, r in enumerate(rows_in):
            if not isinstance(r, dict):
                continue
            iteration = _to_int(r.get("iter", r.get("iteration", i)), i)
            drift = _to_float(r.get("drift", 1.0), 1.0)
            coherence = _to_float(r.get("coherence", 0.0), 0.0)
            contradiction_count = _to_int(
                r.get("contradiction", r.get("contradiction_count", 0)),
                0,
            )
            delta_drift_val = r.get("delta_drift", None)
            delta_drift = None if delta_drift_val is None else _to_float(delta_drift_val, 0.0)
            converged = bool(r.get("converged", False))
            output_excerpt = str(r.get("output_excerpt", r.get("output", "")))
            if len(output_excerpt) > 160:
                output_excerpt = output_excerpt[:157] + "..."
            rows.append(
                {
                    "iter": iteration,
                    "drift": max(0.0, min(1.0, drift)),
                    "coherence": max(0.0, min(1.0, coherence)),
                    "contradiction_count": max(0, contradiction_count),
                    "delta_drift": delta_drift,
                    "converged": converged,
                    "output_excerpt": output_excerpt,
                }
            )

    final_output_excerpt = str(trace_json.get("final_output_excerpt", "") or "")
    if not final_output_excerpt and rows:
        final_output_excerpt = str(rows[-1].get("output_excerpt", "") or "")
    if len(final_output_excerpt) > 400:
        final_output_excerpt = final_output_excerpt[:397] + "..."

    converged = bool(trace_json.get("converged", False))
    if not converged and rows:
        converged = bool(rows[-1].get("converged", False))

    iterations_count = _to_int(trace_json.get("iterations_count", len(rows)), len(rows))
    return {
        "iterations": rows,
        "converged": converged,
        "iterations_count": iterations_count,
        "final_output_excerpt": final_output_excerpt,
    }


def _build_convergence_trace_rows(trace_rows: List[Dict[str, Any]]) -> str:
    if not trace_rows:
        return "<tr><td colspan='7'>no convergence trace</td></tr>"
    rows: List[str] = []
    for r in trace_rows:
        contrad = _to_int(r.get("contradiction_count", 0), 0)
        contrad_cls = "ok" if contrad <= 0 else "ng"
        delta_drift = r.get("delta_drift", None)
        delta_drift_text = "-" if delta_drift is None else f"{_to_float(delta_drift, 0.0):+.4f}"
        output_excerpt = str(r.get("output_excerpt", "") or "")
        rows.append(
            "<tr>"
            f"<td>{_to_int(r.get('iter', 0), 0)}</td>"
            f"<td>{_to_float(r.get('drift', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(r.get('coherence', 0.0), 0.0):.4f}</td>"
            f"<td class='{contrad_cls}'>{contrad}</td>"
            f"<td>{delta_drift_text}</td>"
            f"<td>{str(bool(r.get('converged', False))).lower()}</td>"
            f"<td>{output_excerpt}</td>"
            "</tr>"
        )
    return "".join(rows)


def _build_convergence_stability_kpi(convergence_trace: Dict[str, Any]) -> Dict[str, float]:
    rows = convergence_trace.get("iterations", [])
    if not isinstance(rows, list) or not rows:
        return {
            "stability_score": 0.0,
            "steps_score": 0.0,
            "final_quality_score": 0.0,
            "monotonicity_score": 0.0,
            "variance_score": 0.0,
            "contradiction_score": 0.0,
            "iterations": 0.0,
        }

    n = float(len(rows))
    drifts = [_to_float(r.get("drift", 1.0), 1.0) for r in rows if isinstance(r, dict)]
    coherences = [_to_float(r.get("coherence", 0.0), 0.0) for r in rows if isinstance(r, dict)]
    contradictions = [_to_int(r.get("contradiction_count", 0), 0) for r in rows if isinstance(r, dict)]
    if not drifts or not coherences or not contradictions:
        return {
            "stability_score": 0.0,
            "steps_score": 0.0,
            "final_quality_score": 0.0,
            "monotonicity_score": 0.0,
            "variance_score": 0.0,
            "contradiction_score": 0.0,
            "iterations": n,
        }

    # 1) steps to converge (短いほど高評価)
    steps_score = 1.0 - min(max((n - 1.0) / 7.0, 0.0), 1.0)

    # 2) final quality
    final_drift = max(0.0, min(1.0, drifts[-1]))
    final_coherence = max(0.0, min(1.0, coherences[-1]))
    final_contradiction = max(0, contradictions[-1])
    final_quality_score = (
        0.45 * (1.0 - final_drift)
        + 0.45 * final_coherence
        + 0.10 * (1.0 if final_contradiction == 0 else 0.0)
    )

    # 3) monotonicity (drift下降 + coherence上昇)
    drift_decrease_count = 0.0
    coh_increase_count = 0.0
    pairs = max(1.0, n - 1.0)
    for i in range(1, len(drifts)):
        if drifts[i] <= drifts[i - 1]:
            drift_decrease_count += 1.0
    for i in range(1, len(coherences)):
        if coherences[i] >= coherences[i - 1]:
            coh_increase_count += 1.0
    monotonicity_score = 0.5 * (drift_decrease_count / pairs) + 0.5 * (coh_increase_count / pairs)

    # 4) variance (終盤3点の安定性)
    k = min(3, len(drifts))
    tail_drifts = drifts[-k:]
    tail_mean = sum(tail_drifts) / float(k)
    tail_var = sum((x - tail_mean) ** 2 for x in tail_drifts) / float(k)
    variance_score = 1.0 - min(max(tail_var / 0.02, 0.0), 1.0)

    # 5) contradiction ratio
    contradiction_ratio = sum(1.0 for c in contradictions if c > 0) / n
    contradiction_score = 1.0 - min(max(contradiction_ratio, 0.0), 1.0)

    stability_score = (
        0.20 * steps_score
        + 0.30 * final_quality_score
        + 0.20 * monotonicity_score
        + 0.15 * variance_score
        + 0.15 * contradiction_score
    )
    stability_score = max(0.0, min(1.0, stability_score))

    return {
        "stability_score": stability_score,
        "steps_score": steps_score,
        "final_quality_score": final_quality_score,
        "monotonicity_score": monotonicity_score,
        "variance_score": variance_score,
        "contradiction_score": contradiction_score,
        "iterations": n,
    }


def _build_convergence_stability_trend(rows: List[Dict[str, Any]], days: int = 7) -> Dict[str, List[Any]]:
    recent = [r for r in rows if isinstance(r, dict)][-days:]
    out = {
        "labels": [],
        "stability": [],
        "final_quality": [],
        "steps": [],
    }
    for r in recent:
        ts = str(r.get("timestamp", ""))
        label = ts[5:10] if len(ts) >= 10 else ts
        out["labels"].append(label)
        out["stability"].append(_to_float(r.get("stability_score", 0.0), 0.0))
        out["final_quality"].append(_to_float(r.get("final_quality_score", 0.0), 0.0))
        out["steps"].append(_to_float(r.get("steps_score", 0.0), 0.0))
    return out


def _build_convergence_drift_trend(rows: List[Dict[str, Any]], days: int = 7) -> Dict[str, List[Any]]:
    recent = [r for r in rows if isinstance(r, dict)][-days:]
    out = {
        "labels": [],
        "likelihood": [],
        "levels": [],
    }
    for r in recent:
        ts = str(r.get("timestamp", ""))
        label = ts[5:10] if len(ts) >= 10 else ts
        out["labels"].append(label)
        out["likelihood"].append(_to_float(r.get("likelihood", 0.0), 0.0))
        out["levels"].append(str(r.get("level", "Low")))
    return out


def _build_status_rows(tasks: List[Dict[str, Any]]) -> str:
    rows = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        status = str(t.get("status", ""))
        cls = "ok" if status == "success" else "ng"
        rows.append(
            "<tr>"
            f"<td>{t.get('name','')}</td>"
            f"<td>{t.get('last_result','')}</td>"
            f"<td>{t.get('last_run_time','')}</td>"
            f"<td>{t.get('next_run_time','')}</td>"
            f"<td class='{cls}'>{status}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='5'>no tasks</td></tr>"


def _build_heal_rows(attempts: List[Dict[str, Any]]) -> str:
    rows = []
    for a in attempts:
        if not isinstance(a, dict):
            continue
        retry_status = str(a.get("retry_status", ""))
        cls = "ok" if retry_status == "success" else "ng"
        rows.append(
            "<tr>"
            f"<td>{a.get('task','')}</td>"
            f"<td>{a.get('initial_status','')}</td>"
            f"<td class='{cls}'>{retry_status}</td>"
            f"<td>{a.get('timestamp','')}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no retries</td></tr>"


def _build_plan_rows(changes: List[Dict[str, Any]]) -> str:
    rows = []
    for c in changes:
        if not isinstance(c, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{c.get('task','')}</td>"
            f"<td>{c.get('current_time','')}</td>"
            f"<td>{c.get('recommended_time','')}</td>"
            f"<td>{c.get('shift_minutes','')}</td>"
            f"<td>{c.get('reason','')}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='5'>no proposals</td></tr>"


def _build_kv_rows(data: Dict[str, Any], value_fmt: str = "{v}") -> str:
    rows = []
    for k in sorted(data.keys()):
        v = data.get(k)
        if isinstance(v, float):
            rendered = value_fmt.format(v=f"{v:.6f}")
        else:
            rendered = str(v)
        rows.append(f"<tr><td>{k}</td><td>{rendered}</td></tr>")
    return "".join(rows) or "<tr><td colspan='2'>no data</td></tr>"


def _build_parallel_ranked_rows(ranked: List[Dict[str, Any]]) -> str:
    rows: List[str] = []
    for r in ranked:
        if not isinstance(r, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{str(r.get('name', '-'))}</td>"
            f"<td>{_to_float(r.get('score', 0.0), 0.0):.6f}</td>"
            f"<td>{_to_float(r.get('base_score', 0.0), 0.0):.6f}</td>"
            f"<td>{_to_float(r.get('quality_adjustment', 0.0), 0.0):+.6f}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no ranked proposals</td></tr>"


def _build_parallel_multi_compare_rows(profiles: List[Dict[str, Any]], gene_thresholds: Dict[str, float]) -> str:
    def _short_gene_label(row: Dict[str, Any]) -> str:
        contrib = row.get("winner_contributions", {})
        if not isinstance(contrib, dict) or not contrib:
            return "-"
        neutral_epsilon = _to_float(gene_thresholds.get("neutral_epsilon"), DEFAULT_GENE_THRESHOLDS["neutral_epsilon"])
        combo_threshold = _to_float(gene_thresholds.get("combo_threshold"), DEFAULT_GENE_THRESHOLDS["combo_threshold"])
        heavy_threshold = _to_float(gene_thresholds.get("heavy_threshold"), DEFAULT_GENE_THRESHOLDS["heavy_threshold"])
        labels = {
            "policy_net": "policy",
            "evolution_net": "evolution",
            "civilization_trend_net": "trend",
            "driver_affinity_net": "driver",
        }
        scored = []
        for k, label in labels.items():
            v = _to_float(contrib.get(k, 0.0), 0.0)
            scored.append((label, v, abs(v)))
        scored.sort(key=lambda x: x[2], reverse=True)
        if not scored or scored[0][2] < neutral_epsilon:
            return "neutral"
        pos = [x for x in scored if x[1] > 0.0]
        if len(pos) >= 2 and pos[1][1] >= combo_threshold:
            return f"{pos[0][0]}+{pos[1][0]}"
        top = scored[0]
        if top[1] >= heavy_threshold:
            return f"{top[0]}-heavy"
        if top[1] > 0:
            return top[0]
        return f"{top[0]}-avoid"

    rows: List[str] = []
    sorted_profiles = sorted(
        [p for p in profiles if isinstance(p, dict)],
        key=lambda p: _to_float(p.get("composite_score", 0.0), 0.0),
        reverse=True,
    )
    for idx, p in enumerate(sorted_profiles, start=1):
        flags = p.get("insight_flags", [])
        if isinstance(flags, list):
            flags_text = ", ".join(str(x) for x in flags[:3]) if flags else "-"
        else:
            flags_text = "-"
        rows.append(
            "<tr>"
            f"<td>{idx}</td>"
            f"<td>{str(p.get('profile', '-'))}</td>"
            f"<td>{_to_float(p.get('composite_score', 0.0), 0.0):.3f}</td>"
            f"<td>{_to_float(p.get('selected_score', 0.0), 0.0):.3f}</td>"
            f"<td>{str(p.get('insight_status', '-'))}</td>"
            f"<td>{flags_text}</td>"
            f"<td>{_short_gene_label(p)}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='7'>no civilization profiles</td></tr>"


def _summarize_parallel_snapshot_quality(quality: Dict[str, Any]) -> Dict[str, float]:
    if not isinstance(quality, dict) or not quality:
        return {"avg_stability": 0.0, "avg_drift": 0.0, "avg_risk": 0.0}
    stabilities: List[float] = []
    drifts: List[float] = []
    risks: List[float] = []
    for q in quality.values():
        if not isinstance(q, dict):
            continue
        stabilities.append(_to_float(q.get("stability_score", 0.0), 0.0))
        drifts.append(_to_float(q.get("drift_score", 0.0), 0.0))
        risks.append(_to_float(q.get("risk_score", 0.0), 0.0))
    if not stabilities:
        return {"avg_stability": 0.0, "avg_drift": 0.0, "avg_risk": 0.0}
    n = float(len(stabilities))
    return {
        "avg_stability": sum(stabilities) / n,
        "avg_drift": sum(drifts) / n,
        "avg_risk": sum(risks) / n,
    }


def _build_parallel_decision_weight_trend(rows: List[Dict[str, Any]], days: int = 7) -> Dict[str, List[Any]]:
    out = {
        "dates": [],
        "alpha": [],
        "beta": [],
        "gamma": [],
        "lr_alpha": [],
        "lr_beta": [],
        "lr_gamma": [],
        "quality_stability": [],
        "quality_drift": [],
        "quality_risk": [],
    }
    for r in rows[-days:]:
        if not isinstance(r, dict):
            continue
        wa = r.get("weights_after", {})
        if not isinstance(wa, dict):
            continue
        sq = r.get("snapshot_quality_summary", {})
        if not isinstance(sq, dict):
            sq = {}
        q_stability = _to_float(r.get("avg_stability", sq.get("avg_stability", 0.0)), 0.0)
        q_drift = _to_float(r.get("avg_drift", sq.get("avg_drift", 0.0)), 0.0)
        q_risk = _to_float(r.get("avg_risk", sq.get("avg_risk", 0.0)), 0.0)
        out["dates"].append(str(r.get("timestamp", "")))
        out["alpha"].append(_to_float(wa.get("alpha", 0.0), 0.0))
        out["beta"].append(_to_float(wa.get("beta", 0.0), 0.0))
        out["gamma"].append(_to_float(wa.get("gamma", 0.0), 0.0))
        out["lr_alpha"].append(_to_float(r.get("used_lr_alpha", 0.0), 0.0))
        out["lr_beta"].append(_to_float(r.get("used_lr_beta", 0.0), 0.0))
        out["lr_gamma"].append(_to_float(r.get("used_lr_gamma", 0.0), 0.0))
        out["quality_stability"].append(q_stability)
        out["quality_drift"].append(q_drift)
        out["quality_risk"].append(q_risk)
    return out


def _pearson_corr(x: List[float], y: List[float]) -> float:
    n = min(len(x), len(y))
    if n < 2:
        return 0.0
    xs = [float(v) for v in x[:n]]
    ys = [float(v) for v in y[:n]]
    mx = sum(xs) / n
    my = sum(ys) / n
    vx = 0.0
    vy = 0.0
    cov = 0.0
    for i in range(n):
        dx = xs[i] - mx
        dy = ys[i] - my
        vx += dx * dx
        vy += dy * dy
        cov += dx * dy
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    return cov / ((vx ** 0.5) * (vy ** 0.5))


def _build_parallel_decision_corr_kpis(trend: Dict[str, List[Any]]) -> Dict[str, float]:
    alpha = [_to_float(v, 0.0) for v in trend.get("alpha", [])]
    beta = [_to_float(v, 0.0) for v in trend.get("beta", [])]
    gamma = [_to_float(v, 0.0) for v in trend.get("gamma", [])]
    q_stability = [_to_float(v, 0.0) for v in trend.get("quality_stability", [])]
    q_drift = [_to_float(v, 0.0) for v in trend.get("quality_drift", [])]
    q_risk = [_to_float(v, 0.0) for v in trend.get("quality_risk", [])]
    return {
        "corr_alpha_stability": _pearson_corr(alpha, q_stability),
        "corr_beta_drift": _pearson_corr(beta, q_drift),
        "corr_gamma_risk": _pearson_corr(gamma, q_risk),
    }


def _build_string_list_rows(items: List[Any], empty_msg: str = "no data") -> str:
    lines = []
    for x in items:
        lines.append(f"<tr><td>{str(x)}</td></tr>")
    return "".join(lines) or f"<tr><td>{empty_msg}</td></tr>"


def _sort_evolution_speed_reason(reason: Any) -> str:
    raw = str(reason or "")
    if not raw.strip():
        return ""
    seen: set[str] = set()
    labels: List[str] = []
    for token in raw.split("|"):
        t = token.strip()
        if not t or t in seen:
            continue
        seen.add(t)
        labels.append(t)
    flips = [x for x in labels if x.startswith("flip_freq_lv")]
    others = [x for x in labels if not x.startswith("flip_freq_lv")]
    return "|".join(others + flips)


def _build_history_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{_to_int(h.get('failure_count', 0))}</td>"
            f"<td>{_to_int(h.get('heal_count', 0))}</td>"
            f"<td>{_to_int(h.get('heal_success', 0))}</td>"
            f"<td>{_to_float(h.get('avg_plan_shift_minutes', 0.0), 0.0):.2f}</td>"
            f"<td>{_to_int(h.get('auto_apply_count', 0))}</td>"
            f"<td>{_to_float(h.get('decision_trace_weighted_score', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_int(h.get('decision_trace_final_shift_minutes', 0))}</td>"
            f"<td>{h.get('decision_trace_reason','')}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='9'>no history</td></tr>"


def _history_insight(history: List[Dict[str, Any]]) -> str:
    if len(history) < 2:
        return "履歴がまだ少ないため、7〜14日推移の評価は次回以降に有効になります。"
    recent = history[-14:]
    failures = [_to_int(x.get("failure_count", 0)) for x in recent if isinstance(x, dict)]
    heals = [_to_int(x.get("heal_success", 0)) for x in recent if isinstance(x, dict)]
    shifts = [_to_float(x.get("avg_plan_shift_minutes", 0.0), 0.0) for x in recent if isinstance(x, dict)]
    if failures and failures[-1] > failures[0]:
        return "失敗件数が増加傾向です。Self-Heal対象タスクの原因を優先確認してください。"
    if heals and sum(heals) > 0 and failures and failures[-1] == 0:
        return "Self-Healが機能し、直近は安定運用です。提案シフトを小さく維持できます。"
    if shifts and max(abs(x) for x in shifts) >= 20:
        return "提案シフトが大きめです。Kernel/Zero-API の変動が強い可能性があります。"
    return "全体は安定推移です。Scheduler OS の提案モードを継続して観測してください。"


def _build_trace_timeline_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{_to_float(h.get('decision_trace_weighted_score', 0.0), 0.0):.6f}</td>"
            f"<td>{_to_int(h.get('decision_trace_final_shift_minutes', 0))}</td>"
            f"<td>{h.get('decision_trace_reason','')}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no trace timeline</td></tr>"


def _build_components_heatmap(history: List[Dict[str, Any]]) -> str:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    keys = []
    for h in recent:
        comp = h.get("decision_trace_components", {})
        if isinstance(comp, dict):
            for k in comp.keys():
                if k not in keys:
                    keys.append(k)
    if not keys:
        return "<table><thead><tr><th>component</th><th>no data</th></tr></thead><tbody><tr><td colspan='2'>no components</td></tr></tbody></table>"

    max_v = 1.0
    for h in recent:
        comp = h.get("decision_trace_components", {})
        if isinstance(comp, dict):
            for k in keys:
                max_v = max(max_v, abs(_to_float(comp.get(k, 0.0), 0.0)))

    head = "<th>component \\ date</th>" + "".join(f"<th>{h.get('date','')}</th>" for h in recent)
    body_rows = []
    for k in keys:
        cells = []
        for h in recent:
            comp = h.get("decision_trace_components", {})
            v = _to_float((comp or {}).get(k, 0.0), 0.0) if isinstance(comp, dict) else 0.0
            ratio = min(1.0, abs(v) / max_v) if max_v > 0 else 0.0
            alpha = 0.08 + 0.82 * ratio
            bg = f"rgba(31,91,143,{alpha:.3f})"
            fg = "#fff" if ratio > 0.55 else "#1d2128"
            cells.append(f'<td style="background:{bg};color:{fg};text-align:center">{v:.3f}</td>')
        body_rows.append(f"<tr><th>{k}</th>{''.join(cells)}</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def _build_trace_series(history: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    return {
        "dates": [str(h.get("date", "")) for h in recent],
        "weighted_scores": [_to_float(h.get("decision_trace_weighted_score", 0.0), 0.0) for h in recent],
        "final_shifts": [_to_int(h.get("decision_trace_final_shift_minutes", 0), 0) for h in recent],
        "drift_sensor": [_to_float(h.get("decision_trace_drift_sensor", 0.0), 0.0) for h in recent],
        "variance_sensor": [_to_float(h.get("decision_trace_variance_sensor", 0.0), 0.0) for h in recent],
        "contradiction_sensor": [
            _to_float(h.get("decision_trace_contradiction_sensor", 0.0), 0.0) for h in recent
        ],
    }


def _build_weight_series(history: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    keys = list(DEFAULT_WEIGHT_KEYS)
    out: Dict[str, List[Any]] = {"dates": [str(h.get("date", "")) for h in recent]}
    for k in keys:
        out[k] = []
        out[f"{k}_delta"] = []
    for h in recent:
        w = h.get("decision_trace_weights", {})
        d = h.get("decision_trace_weight_delta", {})
        if not isinstance(w, dict):
            w = {}
        if not isinstance(d, dict):
            d = {}
        for k in keys:
            out[k].append(_to_float(w.get(k, 0.0), 0.0))
            out[f"{k}_delta"].append(_to_float(d.get(k, 0.0), 0.0))
    return out


def _build_weight_timeline_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        w = h.get("decision_trace_weights", {})
        d = h.get("decision_trace_weight_delta", {})
        if not isinstance(w, dict):
            w = {}
        if not isinstance(d, dict):
            d = {}
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{_to_float(w.get('drift_variance', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(d.get('drift_variance', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(w.get('match_rate', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(d.get('match_rate', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(w.get('role_ratio_diff', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(d.get('role_ratio_diff', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(w.get('revision_recent', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(d.get('revision_recent', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(w.get('failure_count_recent', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(d.get('failure_count_recent', 0.0), 0.0):+.4f}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='11'>no weight timeline</td></tr>"


def _build_alpha_series(history: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    return {
        "dates": [str(h.get("date", "")) for h in recent],
        "alpha_old": [_to_float(h.get("decision_trace_alpha_old", 0.0), 0.0) for h in recent],
        "alpha_new": [_to_float(h.get("decision_trace_alpha_new", 0.0), 0.0) for h in recent],
    }


def _build_alpha_timeline_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{_to_float(h.get('decision_trace_alpha_old', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(h.get('decision_trace_alpha_new', 0.0), 0.0):.4f}</td>"
            f"<td>{h.get('decision_trace_alpha_reason','')}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no alpha timeline</td></tr>"


def _build_mini_feedback_series(history: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    return {
        "dates": [str(h.get("date", "")) for h in recent],
        "applied": [1 if bool(h.get("mini_feedback_applied", False)) else 0 for h in recent],
        "beta": [_to_float(h.get("mini_feedback_beta", 0.0), 0.0) for h in recent],
    }


def _build_mini_feedback_guard_rows(history: List[Dict[str, Any]]) -> str:
    counts: Dict[str, int] = {}
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        guards = h.get("mini_feedback_guard", [])
        if not isinstance(guards, list):
            continue
        for g in guards:
            key = str(g)
            counts[key] = counts.get(key, 0) + 1
    rows = []
    for k in sorted(counts.keys()):
        rows.append(f"<tr><td>{k}</td><td>{counts[k]}</td></tr>")
    return "".join(rows) or "<tr><td colspan='2'>no guard reasons</td></tr>"


def _build_mini_feedback_timeline_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{str(bool(h.get('mini_feedback_applied', False))).lower()}</td>"
            f"<td>{_to_float(h.get('mini_feedback_beta', 0.0), 0.0):.4f}</td>"
            f"<td>{', '.join(str(x) for x in (h.get('mini_feedback_guard', []) or [])) or '-'}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no mini feedback timeline</td></tr>"


def _build_mini_feedback_source_counts_14d(history: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        s = str(h.get("mini_feedback_law_template_source", "")).strip().lower()
        if not s:
            s = "internal"
        counts[s] = counts.get(s, 0) + 1
    return counts


def _build_mini_feedback_source_rows(history: List[Dict[str, Any]]) -> str:
    counts = _build_mini_feedback_source_counts_14d(history)
    rows = []
    for k in sorted(counts.keys()):
        rows.append(f"<tr><td>{k}</td><td>{counts[k]}</td></tr>")
    return "".join(rows) or "<tr><td colspan='2'>no source data</td></tr>"


def _profile_css_class(profile: str) -> str:
    p = str(profile or "").strip().lower()
    if p == "safe":
        return "info"
    if p == "aggressive":
        return "ng"
    return "ok"


def _build_profile_change_items(history: List[Dict[str, Any]], limit: int = 3) -> List[Dict[str, str]]:
    rows = [h for h in history if isinstance(h, dict)]
    points: List[Dict[str, str]] = []
    prev_profile: str | None = None
    for h in rows:
        date = str(h.get("date", ""))
        profile = str(h.get("evolution_profile", "") or "")
        if not date or not profile:
            continue
        if prev_profile is None or profile != prev_profile:
            points.append({"date": date, "profile": profile})
        prev_profile = profile
    if not points:
        return []
    recent = points[-limit:]
    return list(reversed(recent))


def _build_profile_change_kpi_html(history: List[Dict[str, Any]], limit: int = 3) -> str:
    items = _build_profile_change_items(history, limit=limit)
    if not items:
        return "<div style='font-size:12px'>no profile changes</div>"
    lines = []
    for it in items:
        cls = _profile_css_class(it["profile"])
        lines.append(f"<div style='font-size:12px'><span>{it['date']}</span> → <span class='{cls}'>{it['profile']}</span></div>")
    return "".join(lines)


def _build_profile_change_timeline_html(history: List[Dict[str, Any]], limit: int = 3) -> str:
    items = _build_profile_change_items(history, limit=limit)
    if not items:
        return "<div style='font-size:12px'>no profile changes</div>"
    rows: List[str] = []
    for it in items:
        cls = _profile_css_class(it["profile"])
        rows.append(
            "<div style='display:flex;align-items:center;gap:8px;font-size:12px;line-height:1.4'>"
            f"<span class='{cls}' style='font-size:12px'>●</span>"
            f"<span class='{cls}'>{it['profile']}</span>"
            f"<span style='color:#5b6577'>({it['date']})</span>"
            "</div>"
        )
    return "".join(rows)


def _build_evolution_series(history: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    mode_map = {"normal": 0, "boost": 1, "slowdown": -1, "freeze": -2}
    speed_map = {"normal": 0, "slowdown": -1, "freeze": -2}
    reasoning_map = {"low": 0, "mid": 1, "high": 2}
    return {
        "dates": [str(h.get("date", "")) for h in recent],
        "mode_code": [mode_map.get(str(h.get("evolution_mode", "normal")), 0) for h in recent],
        "speed_code": [speed_map.get(str(h.get("evolution_speed", "normal")), 0) for h in recent],
        "beta_target": [_to_float(h.get("evolution_beta_target", 0.0), 0.0) for h in recent],
        "alpha_target": [_to_float(h.get("evolution_alpha_target", 0.0), 0.0) for h in recent],
        "external_ratio_7d_avg": [
            _to_float(h.get("evolution_law_template_external_ratio_7d_avg", 0.0), 0.0) for h in recent
        ],
        "external_ratio_14d_avg": [
            _to_float(h.get("evolution_law_template_external_ratio_14d_avg", 0.0), 0.0) for h in recent
        ],
        "reasoning_stability_latest": [
            _to_float(h.get("evolution_reasoning_stability_latest", 0.0), 0.0) for h in recent
        ],
        "reasoning_stability_avg_7d": [
            _to_float(h.get("evolution_reasoning_stability_avg_7d", 0.0), 0.0) for h in recent
        ],
        "reasoning_stability_code": [
            reasoning_map.get(str(h.get("evolution_reasoning_stability", "high")), 2) for h in recent
        ],
        "causal_rate_factor": [
            _to_float(h.get("evolution_causal_rate_factor", 1.0), 1.0) for h in recent
        ],
        "lag_score_stability": [
            _to_float(h.get("evolution_lag_score_stability", 0.0), 0.0) for h in recent
        ],
        "causal_effect_score_stability": [
            _to_float(h.get("evolution_causal_effect_score_stability", 0.0), 0.0) for h in recent
        ],
        "causal_speed_factor": [
            _to_float(h.get("evolution_causal_speed_factor", 1.0), 1.0) for h in recent
        ],
        "causal_evolution_bias": [
            _to_float(h.get("evolution_causal_evolution_bias", 0.0), 0.0) for h in recent
        ],
        "causal_bias_run_length": [
            _to_int(h.get("evolution_causal_bias_run_length", 0), 0) for h in recent
        ],
        "causal_speed_drop_streak": [
            _to_int(h.get("evolution_causal_speed_drop_streak", 0), 0) for h in recent
        ],
    }


def _build_evolution_timeline_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        risk_flags = h.get("evolution_risk_flags", [])
        if not isinstance(risk_flags, list):
            risk_flags = []
        spike = "law_template_external_spike" in risk_flags or bool(
            h.get("evolution_law_template_external_spike", False)
        )
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{h.get('evolution_mode','normal')}</td>"
            f"<td>{h.get('evolution_speed','normal')}</td>"
            f"<td>{_to_float(h.get('evolution_beta_target', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(h.get('evolution_alpha_target', 0.0), 0.0):.4f}</td>"
            f"<td>{h.get('evolution_law_dependency','internal-stable')}</td>"
            f"<td>{_to_float(h.get('evolution_law_template_external_ratio_7d_avg', 0.0), 0.0):.3f}</td>"
            f"<td>{_to_float(h.get('evolution_law_template_external_ratio_14d_avg', 0.0), 0.0):.3f}</td>"
            f"<td>{str(spike).lower()}</td>"
            f"<td>{h.get('evolution_reasoning_stability','high')}</td>"
            f"<td>{_to_float(h.get('evolution_reasoning_stability_latest', 0.0), 0.0):.3f}</td>"
            f"<td>{_to_float(h.get('evolution_reasoning_stability_avg_7d', 0.0), 0.0):.3f}</td>"
            f"<td>{str('reasoning_instability' in risk_flags or bool(h.get('evolution_reasoning_instability', False))).lower()}</td>"
            f"<td>{str(bool(h.get('evolution_freeze', False))).lower()}</td>"
            f"<td>{_sort_evolution_speed_reason(h.get('evolution_speed_reason',''))}</td>"
            f"<td>{h.get('evolution_reason','')}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='16'>no evolution timeline</td></tr>"


def _build_flip_negative_kpis_7d(history: List[Dict[str, Any]]) -> Dict[str, float]:
    recent = [h for h in history[-7:] if isinstance(h, dict)]
    if not recent:
        return {"count_7d": 0.0, "ratio_7d": 0.0}
    cnt = 0
    for h in recent:
        flip = str(h.get("evolution_causal_bias_flip", "none"))
        if flip == "positive_to_negative":
            cnt += 1
    ratio = float(cnt) / float(len(recent))
    return {"count_7d": float(cnt), "ratio_7d": ratio}


def _build_flip_negative_trend_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-7:]:
        if not isinstance(h, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{h.get('evolution_causal_bias_flip', 'none')}</td>"
            f"<td>{_to_int(h.get('evolution_flip_negative_level_7d', 0), 0)}</td>"
            f"<td>{str(bool(h.get('evolution_causal_flip_slowdown_applied', False))).lower()}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no flip-negative trend</td></tr>"


def _build_reasoning_mode_heatmap(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    recent = [h for h in history[-14:] if isinstance(h, dict)]
    modes: List[str] = []
    days: List[str] = []
    for h in recent:
        days.append(str(h.get("date", "")))
        modes.append(str(h.get("reasoning_mode", "stable") or "stable").lower())
    counts = {"safe": 0, "stable": 0, "fast": 0}
    for m in modes:
        if m in counts:
            counts[m] += 1
    total = len(modes) or 1
    ratio = {k: (counts[k] / total if len(modes) else 0.0) for k in counts.keys()}
    return {"days": days, "modes": modes, "counts": counts, "ratio": ratio}


def _build_reasoning_mode_heatmap_cells(heatmap: Dict[str, Any]) -> str:
    modes = heatmap.get("modes", [])
    days = heatmap.get("days", [])
    if not isinstance(modes, list) or not isinstance(days, list) or not modes:
        return "<tr><td colspan='14'>no reasoning mode data</td></tr>"
    cells = []
    for i, m in enumerate(modes):
        mode = str(m).lower()
        cls = f"heat-{mode}" if mode in ("safe", "stable", "fast") else "heat-unknown"
        day = str(days[i]) if i < len(days) else ""
        cells.append(f"<td class='{cls}' title='{day}'>{mode}</td>")
    return "<tr>" + "".join(cells) + "</tr>"


def _build_reasoning_mode_transition_matrix(history: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    modes = ["safe", "stable", "fast"]
    matrix: Dict[str, Dict[str, int]] = {m: {n: 0 for n in modes} for m in modes}
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    seq = [str(h.get("reasoning_mode", "stable") or "stable").lower() for h in recent]
    for a, b in zip(seq, seq[1:]):
        if a in matrix and b in matrix[a]:
            matrix[a][b] += 1
    return matrix


def _build_reasoning_mode_transition_rows(matrix: Dict[str, Dict[str, int]]) -> str:
    modes = ["safe", "stable", "fast"]
    rows: List[str] = []
    for src in modes:
        row = matrix.get(src, {})
        rows.append(
            "<tr>"
            f"<th>{src}</th>"
            f"<td>{_to_int(row.get('safe', 0), 0)}</td>"
            f"<td>{_to_int(row.get('stable', 0), 0)}</td>"
            f"<td>{_to_int(row.get('fast', 0), 0)}</td>"
            "</tr>"
        )
    return "".join(rows)


def _build_zero_drift_kpis(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    zc = sum(1 for h in recent if bool(h.get("zero_drift_auto", False)))
    defrost_count = sum(
        1 for h in recent if str(h.get("evolution_zero_drift_state", "normal")).lower() == "defrost"
    )
    defrost_rows = [
        h for h in recent if str(h.get("evolution_zero_drift_state", "normal")).lower() == "defrost"
    ]
    last_defrost_reason = str(defrost_rows[-1].get("evolution_zero_drift_defrost_reason", "")) if defrost_rows else ""
    latest = recent[-1] if recent else {}
    return {
        "zero_drift_auto_count_30d": zc,
        "safe_to_safe_ratio_30d": _to_float(latest.get("safe_to_safe_ratio_30d", 0.0), 0.0),
        "reasoning_stability_avg_7d": _to_float(latest.get("evolution_reasoning_stability_avg_7d", 0.0), 0.0),
        "last_zero_drift_reason": str(latest.get("zero_drift_reason", "")),
        "defrost_events_count_30d": defrost_count,
        "last_defrost_reason": last_defrost_reason,
    }


def _build_zero_drift_timeline_cells(history: List[Dict[str, Any]]) -> str:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    if not recent:
        return "<tr><td colspan='30'>no zero-drift timeline</td></tr>"
    cells: List[str] = []
    for h in recent:
        date = str(h.get("date", ""))
        mode = str(h.get("reasoning_mode", "stable") or "stable").lower()
        zero_drift_auto = bool(h.get("zero_drift_auto", False))
        zero_drift_defrost = str(h.get("evolution_zero_drift_state", "normal")).lower() == "defrost"
        reason = str(h.get("zero_drift_reason", ""))
        if zero_drift_defrost:
            cls = "zd-defrost"
            label = "DF"
        elif zero_drift_auto:
            cls = "zd-auto"
            label = "ZD"
        elif mode == "safe":
            cls = "zd-safe"
            label = "S"
        elif mode == "fast":
            cls = "zd-fast"
            label = "F"
        else:
            cls = "zd-stable"
            label = "M"
        title = (
            f"{date} | mode={mode} | zero_drift_auto={str(zero_drift_auto).lower()} | "
            f"zero_drift_defrost={str(zero_drift_defrost).lower()}"
        )
        if reason:
            title += f" | {reason}"
        title = title.replace("'", "&#39;")
        cells.append(f"<td class='{cls}' title='{title}'>{label}</td>")
    return "<tr>" + "".join(cells) + "</tr>"


def _build_zero_drift_trigger_rows(history: List[Dict[str, Any]]) -> str:
    rows = []
    for h in history[-30:]:
        if not isinstance(h, dict):
            continue
        reason = str(h.get("zero_drift_reason", ""))
        risk_trigger = (
            "risk_flag=" in reason
            or bool(h.get("evolution_reasoning_instability", False))
            or bool(h.get("evolution_law_template_external_spike", False))
        )
        rows.append(
            "<tr>"
            f"<td>{h.get('date','')}</td>"
            f"<td>{str(bool(h.get('zero_drift_auto', False))).lower()}</td>"
            f"<td>{_to_float(h.get('safe_to_safe_ratio_30d', 0.0), 0.0):.3f}</td>"
            f"<td>{h.get('evolution_reasoning_stability','high')}</td>"
            f"<td>{_to_float(h.get('evolution_reasoning_stability_avg_7d', 0.0), 0.0):.3f}</td>"
            f"<td>{str(risk_trigger).lower()}</td>"
            f"<td>{reason or '-'}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='7'>no zero-drift triggers</td></tr>"


def _build_zero_drift_rate_correlation(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    points: List[Dict[str, Any]] = []
    for h in recent:
        points.append(
            {
                "date": str(h.get("date", "")),
                "rate": _to_float(h.get("evolution_rule_update_rate", 1.0), 1.0),
                "stability": _to_float(h.get("evolution_reasoning_stability_latest", 1.0), 1.0),
                "zd_state": str(h.get("evolution_zero_drift_state", "normal") or "normal").lower(),
            }
        )

    if points:
        avg_rate = sum(_to_float(p.get("rate", 0.0), 0.0) for p in points) / len(points)
        avg_stability = sum(_to_float(p.get("stability", 0.0), 0.0) for p in points) / len(points)
        last_state = str(points[-1].get("zd_state", "normal"))
    else:
        avg_rate = 0.0
        avg_stability = 0.0
        last_state = "normal"

    zero_drift_count = sum(1 for p in points if str(p.get("zd_state", "normal")) == "auto")
    state_counts = {"normal": 0, "auto": 0, "defrost": 0}
    for p in points:
        s = str(p.get("zd_state", "normal")).lower()
        if s not in state_counts:
            s = "normal"
        state_counts[s] += 1
    return {
        "points": points,
        "zero_drift_auto_count_30d": zero_drift_count,
        "avg_rule_update_rate_30d": avg_rate,
        "avg_stability_30d": avg_stability,
        "last_zero_drift_state": last_state,
        "state_counts": state_counts,
    }


def _build_zero_drift_rate_correlation_rows(correlation: Dict[str, Any]) -> str:
    points = correlation.get("points", [])
    if not isinstance(points, list) or not points:
        return "<tr><td colspan='4'>no correlation data</td></tr>"
    rows: List[str] = []
    for p in points:
        if not isinstance(p, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{str(p.get('date', ''))}</td>"
            f"<td>{_to_float(p.get('rate', 0.0), 0.0):.3f}</td>"
            f"<td>{_to_float(p.get('stability', 0.0), 0.0):.3f}</td>"
            f"<td>{str(p.get('zd_state', 'normal'))}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no correlation data</td></tr>"


def _extract_rate_reason(history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for h in history[-30:]:
        if not isinstance(h, dict):
            continue
        f = h.get("evolution_rule_update_rate_factors", {})
        if not isinstance(f, dict):
            f = {}
        rows.append(
            {
                "date": str(h.get("date", "")),
                "base": f.get("base_rate"),
                "stab": f.get("stability_factor"),
                "drift": f.get("drift_factor"),
                "spike": f.get("spike_factor"),
                "final": f.get("final_rate"),
            }
        )
    return rows


def _build_rate_reason_rows(data: List[Dict[str, Any]]) -> str:
    if not data:
        return "<tr><td colspan='6'>no rate breakdown data</td></tr>"
    trs: List[str] = []
    for d in data:
        base = d.get("base")
        stab = d.get("stab")
        drift = d.get("drift")
        spike = d.get("spike")
        final = d.get("final")
        trs.append(
            "<tr>"
            f"<td>{d.get('date', '')}</td>"
            f"<td>{'-' if base is None else f'{_to_float(base, 0.0):.2f}'}</td>"
            f"<td>{'-' if stab is None else f'{_to_float(stab, 0.0):.2f}'}</td>"
            f"<td>{'-' if drift is None else f'{_to_float(drift, 0.0):.2f}'}</td>"
            f"<td>{'-' if spike is None else f'{_to_float(spike, 0.0):.2f}'}</td>"
            f"<td>{'-' if final is None else f'{_to_float(final, 0.0):.2f}'}</td>"
            "</tr>"
        )
    return "".join(trs)


def _corr(xs: List[float], ys: List[float]) -> float:
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / ((vx ** 0.5) * (vy ** 0.5))


def _bucket_stability(v: float) -> str:
    if v < 0.60:
        return "low"
    if v < 0.80:
        return "mid"
    return "high"


def _bucket_rate(v: float) -> str:
    if v < 0.40:
        return "low"
    if v < 0.70:
        return "mid"
    return "high"


def _build_causal_influence_data(history: List[Dict[str, Any]]) -> Dict[str, Any]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    zd_states = ["normal", "auto", "defrost"]
    bands = ["low", "mid", "high"]
    m_zd_stability = {s: {b: 0 for b in bands} for s in zd_states}
    m_zd_rate = {s: {b: 0 for b in bands} for s in zd_states}
    m_stability_rate = {b: {c: 0 for c in bands} for b in bands}

    points: List[Dict[str, Any]] = []
    znum: List[float] = []
    stability_vals: List[float] = []
    rate_vals: List[float] = []
    risk_vals: List[float] = []

    zmap = {"normal": 0.0, "auto": 1.0, "defrost": 2.0}

    for h in recent:
        zd = str(h.get("evolution_zero_drift_state", "normal") or "normal").lower()
        if zd not in zd_states:
            zd = "normal"
        stability = _to_float(h.get("evolution_reasoning_stability_latest", 0.0), 0.0)
        rate = _to_float(h.get("evolution_rule_update_rate", 1.0), 1.0)
        risk_flags = h.get("evolution_risk_flags", [])
        if not isinstance(risk_flags, list):
            risk_flags = []
        risk = 1.0 if bool(h.get("evolution_reasoning_instability", False)) or len(risk_flags) > 0 else 0.0
        drift_7d = _to_float(h.get("decision_trace_drift_sensor", 0.0), 0.0)

        sb = _bucket_stability(stability)
        rb = _bucket_rate(rate)
        m_zd_stability[zd][sb] += 1
        m_zd_rate[zd][rb] += 1
        m_stability_rate[sb][rb] += 1

        znum.append(zmap.get(zd, 0.0))
        stability_vals.append(stability)
        rate_vals.append(rate)
        risk_vals.append(risk)
        points.append(
            {
                "date": str(h.get("date", "")),
                "zd_state": zd,
                "stability": stability,
                "rate": rate,
                "risk_flags": ",".join(str(x) for x in risk_flags) if risk_flags else "-",
                "drift_7d": drift_7d,
            }
        )

    return {
        "points": points,
        "corr_zd_rate": _corr(znum, rate_vals),
        "corr_stability_rate": _corr(stability_vals, rate_vals),
        "corr_risk_rate": _corr(risk_vals, rate_vals),
        "matrix_zd_stability": m_zd_stability,
        "matrix_zd_rate": m_zd_rate,
        "matrix_stability_rate": m_stability_rate,
    }


def _build_causal_matrix_rows_zd(matrix: Dict[str, Dict[str, int]]) -> str:
    states = ["normal", "auto", "defrost"]
    rows: List[str] = []
    for s in states:
        row = matrix.get(s, {})
        rows.append(
            "<tr>"
            f"<th>{s}</th>"
            f"<td>{_to_int(row.get('low', 0), 0)}</td>"
            f"<td>{_to_int(row.get('mid', 0), 0)}</td>"
            f"<td>{_to_int(row.get('high', 0), 0)}</td>"
            "</tr>"
        )
    return "".join(rows)


def _build_zero_inference_kpis(
    history: List[Dict[str, Any]],
    plan_inputs: Dict[str, Any],
    decision_trace: Dict[str, Any],
) -> Dict[str, Any]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    drift_vals = [_to_float(h.get("zero_drift", -1.0), -1.0) for h in recent]
    coh_vals = [_to_float(h.get("zero_coherence", -1.0), -1.0) for h in recent]
    st_vals = [_to_float(h.get("zero_stability", -1.0), -1.0) for h in recent]
    drift_vals = [v for v in drift_vals if v >= 0.0]
    coh_vals = [v for v in coh_vals if v >= 0.0]
    st_vals = [v for v in st_vals if v >= 0.0]
    latest = recent[-1] if recent else {}

    latest_drift = _to_float(latest.get("zero_drift", -1.0), -1.0)
    latest_coh = _to_float(latest.get("zero_coherence", -1.0), -1.0)
    latest_st = _to_float(latest.get("zero_stability", -1.0), -1.0)
    latest_refine_iterations = _to_int(latest.get("refine_iterations", 0), 0)
    latest_drift_initial = _to_float(latest.get("drift_initial", -1.0), -1.0)
    latest_drift_final = _to_float(latest.get("drift_final", -1.0), -1.0)
    latest_drift_delta = _to_float(latest.get("drift_delta", 0.0), 0.0)
    latest_drift_ratio = _to_float(latest.get("drift_ratio", -1.0), -1.0)
    if latest_drift < 0.0:
        latest_drift = _to_float(decision_trace.get("zero_drift", plan_inputs.get("zero_drift", 0.0)), 0.0)
    if latest_coh < 0.0:
        latest_coh = _to_float(
            decision_trace.get("zero_coherence", plan_inputs.get("zero_coherence", 0.0)), 0.0
        )
    if latest_st < 0.0:
        latest_st = _to_float(
            decision_trace.get("zero_stability", plan_inputs.get("zero_stability", 0.0)), 0.0
        )
    if latest_refine_iterations <= 0:
        latest_refine_iterations = _to_int(
            decision_trace.get("refine_iterations", plan_inputs.get("refine_iterations", 0)),
            0,
        )
    if latest_drift_initial < 0.0:
        latest_drift_initial = _to_float(
            decision_trace.get("drift_initial", plan_inputs.get("drift_initial", -1.0)),
            -1.0,
        )
    if latest_drift_final < 0.0:
        latest_drift_final = _to_float(
            decision_trace.get("drift_final", plan_inputs.get("drift_final", -1.0)),
            -1.0,
        )
    if abs(latest_drift_delta) < 1e-12:
        latest_drift_delta = _to_float(
            decision_trace.get("drift_delta", plan_inputs.get("drift_delta", 0.0)),
            0.0,
        )
    if latest_drift_ratio < 0.0:
        latest_drift_ratio = _to_float(
            decision_trace.get("drift_ratio", plan_inputs.get("drift_ratio", -1.0)),
            -1.0,
        )
    if latest_drift_ratio < 0.0 and latest_drift_initial > 0.0 and latest_drift_final >= 0.0:
        latest_drift_ratio = latest_drift_final / latest_drift_initial

    refine_iters = [_to_int(h.get("refine_iterations", 0), 0) for h in recent]
    refine_iters = [v for v in refine_iters if v > 0]
    refine_initial = [_to_float(h.get("drift_initial", -1.0), -1.0) for h in recent]
    refine_initial = [v for v in refine_initial if v >= 0.0]
    refine_final = [_to_float(h.get("drift_final", -1.0), -1.0) for h in recent]
    refine_final = [v for v in refine_final if v >= 0.0]
    refine_delta = [_to_float(h.get("drift_delta", 0.0), 0.0) for h in recent]
    refine_ratio = [_to_float(h.get("drift_ratio", -1.0), -1.0) for h in recent]
    refine_ratio = [v for v in refine_ratio if v >= 0.0]

    zero_adopt_count = sum(
        1 for h in recent if str((h.get("reasoning_mode") or "")).lower() in ("zero_drift", "zero_inference")
    )
    adoption_rate = (float(zero_adopt_count) / float(len(recent))) if recent else 0.0

    return {
        "latest_zero_drift": latest_drift,
        "latest_zero_coherence": latest_coh,
        "latest_zero_stability": latest_st,
        "avg_zero_drift_30d": (sum(drift_vals) / len(drift_vals)) if drift_vals else 0.0,
        "avg_zero_coherence_30d": (sum(coh_vals) / len(coh_vals)) if coh_vals else 0.0,
        "avg_zero_stability_30d": (sum(st_vals) / len(st_vals)) if st_vals else 0.0,
        "latest_refine_iterations": latest_refine_iterations,
        "latest_drift_initial": latest_drift_initial if latest_drift_initial >= 0.0 else 0.0,
        "latest_drift_final": latest_drift_final if latest_drift_final >= 0.0 else 0.0,
        "latest_drift_delta": latest_drift_delta,
        "latest_drift_ratio": latest_drift_ratio if latest_drift_ratio >= 0.0 else 0.0,
        "avg_refine_iterations_30d": (sum(refine_iters) / len(refine_iters)) if refine_iters else 0.0,
        "avg_drift_initial_30d": (sum(refine_initial) / len(refine_initial)) if refine_initial else 0.0,
        "avg_drift_final_30d": (sum(refine_final) / len(refine_final)) if refine_final else 0.0,
        "avg_drift_delta_30d": (sum(refine_delta) / len(refine_delta)) if refine_delta else 0.0,
        "avg_drift_ratio_30d": (sum(refine_ratio) / len(refine_ratio)) if refine_ratio else 0.0,
        "adoption_rate_30d": adoption_rate,
    }


def _build_zero_inference_rows(history: List[Dict[str, Any]]) -> str:
    rows: List[str] = []
    for h in history[-14:]:
        if not isinstance(h, dict):
            continue
        date = str(h.get("date", "-"))
        zd = _to_float(h.get("zero_drift", -1.0), -1.0)
        zc = _to_float(h.get("zero_coherence", -1.0), -1.0)
        zs = _to_float(h.get("zero_stability", -1.0), -1.0)
        hp = _to_float(h.get("zero_heal_priority", 1.0), 1.0)
        iters = _to_int(h.get("refine_iterations", 0), 0)
        di = _to_float(h.get("drift_initial", -1.0), -1.0)
        df = _to_float(h.get("drift_final", -1.0), -1.0)
        dd = _to_float(h.get("drift_delta", 0.0), 0.0)
        dr = _to_float(h.get("drift_ratio", -1.0), -1.0)
        mode = str(h.get("reasoning_mode", "stable"))
        di_txt = "-" if di < 0.0 else f"{di:.3f}"
        df_txt = "-" if df < 0.0 else f"{df:.3f}"
        dr_txt = "-" if dr < 0.0 else f"{dr:.3f}"
        rows.append(
            "<tr>"
            f"<td>{date}</td>"
            f"<td>{zd:.3f}</td>"
            f"<td>{zc:.3f}</td>"
            f"<td>{zs:.3f}</td>"
            f"<td>{iters}</td>"
            f"<td>{di_txt}</td>"
            f"<td>{df_txt}</td>"
            f"<td>{dd:+.3f}</td>"
            f"<td>{dr_txt}</td>"
            f"<td>{hp:.3f}</td>"
            f"<td>{mode}</td>"
            "</tr>"
        )
    return "".join(rows) if rows else "<tr><td colspan='11'>no history</td></tr>"


def _build_zero_inference_compare(history: List[Dict[str, Any]]) -> Dict[str, float]:
    recent = [h for h in history if isinstance(h, dict)]
    today = recent[-1] if recent else {}
    yesterday = recent[-2] if len(recent) >= 2 else {}

    def _val(row: Dict[str, Any], key: str) -> float:
        return _to_float(row.get(key, 0.0), 0.0)

    drift_today = _val(today, "zero_drift")
    drift_yesterday = _val(yesterday, "zero_drift")
    stability_today = _val(today, "zero_stability")
    stability_yesterday = _val(yesterday, "zero_stability")
    drift_initial_today = _val(today, "drift_initial")
    drift_initial_yesterday = _val(yesterday, "drift_initial")
    drift_delta_today = _val(today, "drift_delta")
    drift_delta_yesterday = _val(yesterday, "drift_delta")
    refine_iterations_today = _val(today, "refine_iterations")
    refine_iterations_yesterday = _val(yesterday, "refine_iterations")

    drift_vals = [_to_float(h.get("zero_drift", -1.0), -1.0) for h in recent[-30:]]
    drift_vals = [v for v in drift_vals if v >= 0.0]
    avg_drift = (sum(drift_vals) / len(drift_vals)) if drift_vals else 0.0

    return {
        "drift_today": drift_today,
        "drift_yesterday": drift_yesterday,
        "drift_delta_day": drift_today - drift_yesterday,
        "drift_delta_avg": drift_today - avg_drift,
        "stability_today": stability_today,
        "stability_yesterday": stability_yesterday,
        "stability_delta_day": stability_today - stability_yesterday,
        "drift_initial_today": drift_initial_today,
        "drift_initial_delta_day": drift_initial_today - drift_initial_yesterday,
        "drift_delta_today": drift_delta_today,
        "drift_delta_delta_day": drift_delta_today - drift_delta_yesterday,
        "refine_iterations_today": refine_iterations_today,
        "refine_iterations_delta_day": refine_iterations_today - refine_iterations_yesterday,
    }


def _build_causal_matrix_rows_band(matrix: Dict[str, Dict[str, int]]) -> str:
    bands = ["low", "mid", "high"]
    rows: List[str] = []
    for b in bands:
        row = matrix.get(b, {})
        rows.append(
            "<tr>"
            f"<th>{b}</th>"
            f"<td>{_to_int(row.get('low', 0), 0)}</td>"
            f"<td>{_to_int(row.get('mid', 0), 0)}</td>"
            f"<td>{_to_int(row.get('high', 0), 0)}</td>"
            "</tr>"
        )
    return "".join(rows)


def _build_causal_trigger_rows(points: List[Dict[str, Any]]) -> str:
    if not points:
        return "<tr><td colspan='6'>no causal rows</td></tr>"
    rows: List[str] = []
    for p in points:
        rows.append(
            "<tr>"
            f"<td>{p.get('date','')}</td>"
            f"<td>{p.get('zd_state','normal')}</td>"
            f"<td>{_to_float(p.get('stability', 0.0), 0.0):.3f}</td>"
            f"<td>{_to_float(p.get('rate', 0.0), 0.0):.3f}</td>"
            f"<td>{_to_float(p.get('drift_7d', 0.0), 0.0):.3f}</td>"
            f"<td>{p.get('risk_flags','-')}</td>"
            "</tr>"
        )
    return "".join(rows)


def _parse_iso_datetime(text: Any) -> datetime | None:
    s = str(text or "").strip()
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def _filter_causal_rows_by_days(rows: List[Dict[str, Any]], days: int) -> List[Dict[str, Any]]:
    valid = [r for r in rows if isinstance(r, dict)]
    if not valid:
        return []
    timestamps = [_parse_iso_datetime(r.get("timestamp")) for r in valid]
    timestamps = [t for t in timestamps if t is not None]
    ref = max(timestamps) if timestamps else datetime.now(timezone.utc)
    threshold = ref - timedelta(days=days)
    out: List[Dict[str, Any]] = []
    for r in valid:
        ts = _parse_iso_datetime(r.get("timestamp"))
        if ts is None:
            continue
        if ts >= threshold:
            out.append(r)
    return out


def _avg_from_rows(rows: List[Dict[str, Any]], getter) -> float:
    vals = [getter(r) for r in rows]
    vals = [_to_float(v, 0.0) for v in vals]
    return (sum(vals) / len(vals)) if vals else 0.0


def _build_causal_credit_summary(causal_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    r7 = _filter_causal_rows_by_days(causal_rows, 7)
    r30 = _filter_causal_rows_by_days(causal_rows, 30)

    def _credit_val(row: Dict[str, Any], key: str) -> float:
        credit = row.get("credit", {})
        if not isinstance(credit, dict):
            return 0.0
        return _to_float(credit.get(key, 0.0), 0.0)

    def _factor_val(row: Dict[str, Any], key: str) -> float:
        fac = row.get("factors", {})
        if not isinstance(fac, dict):
            return 0.0
        return _to_float(fac.get(key, 0.0), 0.0)

    summary = {
        "rows_7d": len(r7),
        "rows_30d": len(r30),
        "avg_credit_stability_7d": _avg_from_rows(r7, lambda r: _credit_val(r, "stability")),
        "avg_credit_drift_7d": _avg_from_rows(r7, lambda r: _credit_val(r, "drift")),
        "avg_credit_spike_7d": _avg_from_rows(r7, lambda r: _credit_val(r, "spike")),
        "avg_credit_total_7d": _avg_from_rows(
            r7,
            lambda r: _credit_val(r, "stability") + _credit_val(r, "drift") + _credit_val(r, "spike") + _credit_val(r, "external"),
        ),
        "avg_credit_stability_30d": _avg_from_rows(r30, lambda r: _credit_val(r, "stability")),
        "avg_credit_drift_30d": _avg_from_rows(r30, lambda r: _credit_val(r, "drift")),
        "avg_credit_spike_30d": _avg_from_rows(r30, lambda r: _credit_val(r, "spike")),
        "avg_credit_total_30d": _avg_from_rows(
            r30,
            lambda r: _credit_val(r, "stability") + _credit_val(r, "drift") + _credit_val(r, "spike") + _credit_val(r, "external"),
        ),
        "avg_stability_factor_7d": _avg_from_rows(r7, lambda r: _factor_val(r, "stability_factor")),
        "avg_drift_factor_7d": _avg_from_rows(r7, lambda r: _factor_val(r, "drift_factor")),
        "avg_spike_factor_7d": _avg_from_rows(r7, lambda r: _factor_val(r, "spike_factor")),
        "avg_final_rate_7d": _avg_from_rows(r7, lambda r: _factor_val(r, "final_rate")),
    }

    keys = ("stability", "drift", "spike", "external")
    avg7 = {}
    for k in keys:
        avg7[k] = _avg_from_rows(r7, lambda row, kk=k: _credit_val(row, kk))
    pos = sorted([(k, v) for k, v in avg7.items() if v > 0], key=lambda x: x[1], reverse=True)[:3]
    neg = sorted([(k, v) for k, v in avg7.items() if v < 0], key=lambda x: x[1])[:3]
    summary["positive_credit_top3_7d"] = [{"key": k, "value": v} for k, v in pos]
    summary["negative_credit_top3_7d"] = [{"key": k, "value": v} for k, v in neg]
    return summary


def _build_credit_rank_rows(items: List[Dict[str, Any]], empty: str) -> str:
    if not items:
        return f"<tr><td colspan='2'>{empty}</td></tr>"
    rows: List[str] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{str(it.get('key', ''))}</td>"
            f"<td>{_to_float(it.get('value', 0.0), 0.0):+.4f}</td>"
            "</tr>"
        )
    return "".join(rows) or f"<tr><td colspan='2'>{empty}</td></tr>"


def _build_causal_estimator_trend(history: List[Dict[str, Any]], days: int = 7) -> List[Dict[str, Any]]:
    recent = [h for h in history[-days:] if isinstance(h, dict)]
    out: List[Dict[str, Any]] = []
    for h in recent:
        out.append(
            {
                "date": str(h.get("date", "")),
                "score": _to_float(h.get("evolution_causal_score_latest", 0.0), 0.0),
                "confidence": _to_float(h.get("evolution_causal_confidence", 0.2), 0.2),
                "delta_rate": _to_float(h.get("evolution_causal_delta_rate", 0.0), 0.0),
            }
        )
    return out


def _build_causal_estimator_trend_rows(items: List[Dict[str, Any]]) -> str:
    if not items:
        return "<tr><td colspan='4'>no causal estimator trend</td></tr>"
    rows: List[str] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{str(it.get('date', ''))}</td>"
            f"<td>{_to_float(it.get('score', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(it.get('confidence', 0.2), 0.2):.4f}</td>"
            f"<td>{_to_float(it.get('delta_rate', 0.0), 0.0):+.4f}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='4'>no causal estimator trend</td></tr>"


def _lag_corr(xs: List[float], ys: List[float], lag: int = 1) -> float:
    if lag <= 0:
        return _corr(xs, ys)
    if len(xs) <= lag or len(ys) <= lag:
        return 0.0
    return _corr(xs[:-lag], ys[lag:])


def _build_causal_lag_correlations(history: List[Dict[str, Any]]) -> Dict[str, float]:
    recent = [h for h in history[-30:] if isinstance(h, dict)]
    score = [_to_float(h.get("evolution_causal_score_latest", 0.0), 0.0) for h in recent]
    delta = [_to_float(h.get("evolution_causal_delta_rate", 0.0), 0.0) for h in recent]
    stability = [_to_float(h.get("evolution_reasoning_stability_latest", 0.0), 0.0) for h in recent]
    drift = [_to_float(h.get("decision_trace_drift_sensor", 0.0), 0.0) for h in recent]
    rate = [_to_float(h.get("evolution_rule_update_rate", 1.0), 1.0) for h in recent]

    return {
        "score_to_stability_lag1": _lag_corr(score, stability, lag=1),
        "delta_to_drift_lag1": _lag_corr(delta, drift, lag=1),
        "stability_to_rate_lag1": _lag_corr(stability, rate, lag=1),
    }


def _color_for_sign(value: Any, eps: float = 0.01) -> str:
    v = _to_float(value, 0.0)
    if v > eps:
        return "pos"
    if v < -eps:
        return "neg"
    return "neutral"


def _build_causal_evolution_map(
    causal_evolution_rows: List[Dict[str, Any]],
    history: List[Dict[str, Any]],
    days: int = 7,
) -> Dict[str, Any]:
    recent = _filter_causal_rows_by_days(causal_evolution_rows, days)
    recent = recent[-days:]
    mode_by_date: Dict[str, str] = {}
    for h in history:
        if not isinstance(h, dict):
            continue
        mode_by_date[str(h.get("date", ""))] = str(h.get("evolution_mode", "normal"))

    entries: List[Dict[str, Any]] = []
    for r in recent:
        if not isinstance(r, dict):
            continue
        ts = _parse_iso_datetime(r.get("timestamp"))
        if ts is None:
            continue
        d = ts.date().isoformat()
        cv = r.get("causal_vector", {}) if isinstance(r.get("causal_vector"), dict) else {}
        entries.append(
            {
                "date": d,
                "bias": _to_float(r.get("causal_evolution_bias", 0.0), 0.0),
                "speed": _to_float(r.get("causal_speed_factor", 1.0), 1.0),
                "score_stability": _to_float(cv.get("score_stability", 0.0), 0.0),
                "delta_drift": _to_float(cv.get("delta_drift", 0.0), 0.0),
                "stability_rate": _to_float(cv.get("stability_rate", 0.0), 0.0),
                "mode": mode_by_date.get(d, str(r.get("mode", "normal"))),
            }
        )

    def _avg(key: str) -> float:
        vals = [_to_float(e.get(key, 0.0), 0.0) for e in entries]
        return (sum(vals) / len(vals)) if vals else 0.0

    pos_streak = 0
    neg_streak = 0
    for e in reversed(entries):
        if _to_float(e.get("bias", 0.0), 0.0) > 0.0:
            pos_streak += 1
        else:
            break
    for e in reversed(entries):
        if _to_float(e.get("bias", 0.0), 0.0) < 0.0:
            neg_streak += 1
        else:
            break

    return {
        "entries": entries,
        "causal_bias_avg_7d": _avg("bias"),
        "causal_speed_avg_7d": _avg("speed"),
        "vector_score_stability_avg_7d": _avg("score_stability"),
        "vector_delta_drift_avg_7d": _avg("delta_drift"),
        "vector_stability_rate_avg_7d": _avg("stability_rate"),
        "positive_bias_streak": pos_streak,
        "negative_bias_streak": neg_streak,
        "trend_bias_7d": [_to_float(e.get("bias", 0.0), 0.0) for e in entries],
        "trend_speed_7d": [_to_float(e.get("speed", 1.0), 1.0) for e in entries],
        "trend_vector_score_stability_7d": [_to_float(e.get("score_stability", 0.0), 0.0) for e in entries],
        "trend_vector_delta_drift_7d": [_to_float(e.get("delta_drift", 0.0), 0.0) for e in entries],
        "trend_vector_stability_rate_7d": [_to_float(e.get("stability_rate", 0.0), 0.0) for e in entries],
    }


def _build_causal_evolution_map_rows(items: List[Dict[str, Any]]) -> str:
    if not items:
        return "<tr><td colspan='7'>no causal evolution rows</td></tr>"
    rows: List[str] = []
    for it in items:
        if not isinstance(it, dict):
            continue
        bias = _to_float(it.get("bias", 0.0), 0.0)
        speed = _to_float(it.get("speed", 1.0), 1.0)
        s_cls = _color_for_sign(speed - 1.0, eps=0.01)
        b_cls = _color_for_sign(bias, eps=0.01)
        rows.append(
            "<tr>"
            f"<td>{it.get('date','')}</td>"
            f"<td>{it.get('mode','normal')}</td>"
            f"<td class='sign-{b_cls}'>{bias:+.4f}</td>"
            f"<td class='sign-{s_cls}'>{speed:.4f}</td>"
            f"<td>{_to_float(it.get('score_stability', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(it.get('delta_drift', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(it.get('stability_rate', 0.0), 0.0):+.4f}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='7'>no causal evolution rows</td></tr>"


def _build_mini_trace_rows(mini_trace: List[Dict[str, Any]]) -> str:
    rows = []
    for r in mini_trace[-20:]:
        if not isinstance(r, dict):
            continue
        rows.append(
            "<tr>"
            f"<td>{r.get('date','')}</td>"
            f"<td>{r.get('mini_id','')}</td>"
            f"<td>{r.get('role','')}</td>"
            f"<td>{_to_float(r.get('scheduler_policy_score', 0.0), 0.0):.4f}</td>"
            f"<td>{_to_float(r.get('scheduler_policy_bonus', 0.0), 0.0):+.4f}</td>"
            f"<td>{_to_float(r.get('selector_score', 0.0), 0.0):.4f}</td>"
            f"<td>{str(bool(r.get('elite', False))).lower()}</td>"
            f"<td>{str(bool(r.get('retire', False))).lower()}</td>"
            "</tr>"
        )
    return "".join(rows) or "<tr><td colspan='8'>no mini decision trace</td></tr>"


def _build_mini_trace_series(mini_trace: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    grouped: Dict[str, Dict[str, float]] = {}
    for r in mini_trace:
        if not isinstance(r, dict):
            continue
        d = str(r.get("date", ""))
        if not d:
            continue
        g = grouped.setdefault(
            d,
            {
                "count": 0.0,
                "policy_score_sum": 0.0,
                "policy_bonus_sum": 0.0,
                "selector_score_sum": 0.0,
            },
        )
        g["count"] += 1.0
        g["policy_score_sum"] += _to_float(r.get("scheduler_policy_score", 0.0), 0.0)
        g["policy_bonus_sum"] += _to_float(r.get("scheduler_policy_bonus", 0.0), 0.0)
        g["selector_score_sum"] += _to_float(r.get("selector_score", 0.0), 0.0)

    dates = sorted(grouped.keys())[-14:]
    out = {"dates": [], "avg_policy_score": [], "avg_policy_bonus": [], "avg_selector_score": []}
    for d in dates:
        c = max(1.0, grouped[d]["count"])
        out["dates"].append(d)
        out["avg_policy_score"].append(grouped[d]["policy_score_sum"] / c)
        out["avg_policy_bonus"].append(grouped[d]["policy_bonus_sum"] / c)
        out["avg_selector_score"].append(grouped[d]["selector_score_sum"] / c)
    return out


def build_scheduler_dashboard(
    *,
    status_json: Path | None = None,
    heal_json: Path | None = None,
    plan_json: Path | None = None,
    apply_json: Path | None = None,
    history_jsonl: Path | None = None,
    mini_trace_jsonl: Path | None = None,
    mini_trace_health_json: Path | None = None,
    mini_feedback_json: Path | None = None,
    evolution_control_json: Path | None = None,
    causal_credit_log_jsonl: Path | None = None,
    causal_evolution_log_jsonl: Path | None = None,
    parallel_decision_v02_json: Path | None = None,
    parallel_decision_v03_json: Path | None = None,
    parallel_decision_v05_json: Path | None = None,
    parallel_decision_equilibrium_v06_json: Path | None = None,
    parallel_decision_history_jsonl: Path | None = None,
    convergence_trace_json: Path | None = None,
    convergence_trace_history_jsonl: Path | None = None,
    convergence_anomaly_json: Path | None = None,
    convergence_drift_forecast_json: Path | None = None,
    convergence_drift_history_jsonl: Path | None = None,
    convergence_self_heal_json: Path | None = None,
    convergence_self_heal_applied_json: Path | None = None,
    convergence_self_heal_outcome_json: Path | None = None,
    convergence_self_heal_policy_json: Path | None = None,
    convergence_parallel_civilization_insight_json: Path | None = None,
    convergence_parallel_civilization_insight_trend_json: Path | None = None,
    convergence_parallel_multi_compare_json: Path | None = None,
    convergence_parallel_civilization_gene_json: Path | None = None,
    parallel_outputs_history_jsonl: Path | None = None,
    scheduler_alerts_json: Path | None = None,
    scheduler_alerts_history_jsonl: Path | None = None,
    history_validator_report_json: Path | None = None,
    alert_precision_summary_json: Path | None = None,
    auto_thresholds_json: Path | None = None,
    auto_threshold_report_json: Path | None = None,
    gene_threshold_json: Path | None = None,
    github_sync_result_json: Path | None = None,
    github_sync_history_jsonl: Path | None = None,
    snapshot_store_dir: Path | None = None,
    window_days: int = 7,
    calendar_days: int = 30,
    output_html: Path | None = None,
) -> Path:
    status = _read_json(status_json or DEFAULT_STATUS_PATH)
    heal = _read_json(heal_json or DEFAULT_HEAL_PATH)
    plan = _read_json(plan_json or DEFAULT_PLAN_PATH)
    apply_result = _read_json(apply_json or DEFAULT_APPLY_PATH)
    history = _read_jsonl(history_jsonl or DEFAULT_HISTORY_PATH)
    mini_trace = _read_jsonl(mini_trace_jsonl or DEFAULT_MINI_TRACE_PATH)
    mini_trace_health = _read_json(mini_trace_health_json or DEFAULT_MINI_TRACE_HEALTH_PATH)
    mini_feedback = _read_json(mini_feedback_json or DEFAULT_MINI_FEEDBACK_PATH)
    evolution_control = _read_json(evolution_control_json or DEFAULT_EVOLUTION_CONTROL_PATH)
    causal_credit_rows = _read_jsonl(causal_credit_log_jsonl or DEFAULT_CAUSAL_CREDIT_LOG_PATH)
    causal_evolution_rows = _read_jsonl(causal_evolution_log_jsonl or DEFAULT_CAUSAL_EVOLUTION_LOG_PATH)
    parallel_decision_v02 = _read_json(parallel_decision_v02_json or DEFAULT_PARALLEL_DECISION_V02_PATH)
    parallel_decision_v03 = _read_json(parallel_decision_v03_json or DEFAULT_PARALLEL_DECISION_V03_PATH)
    parallel_decision_v05 = _read_json(parallel_decision_v05_json or DEFAULT_PARALLEL_DECISION_V05_PATH)
    parallel_decision_eq_v06 = _read_json(
        parallel_decision_equilibrium_v06_json or DEFAULT_PARALLEL_DECISION_EQUILIBRIUM_V06_PATH
    )
    parallel_decision_history = _read_jsonl(
        parallel_decision_history_jsonl or DEFAULT_PARALLEL_DECISION_HISTORY_PATH
    )
    convergence_trace = _normalize_convergence_trace(
        _read_json(convergence_trace_json or DEFAULT_CONVERGENCE_TRACE_PATH)
    )
    convergence_trace_history = _read_jsonl(
        convergence_trace_history_jsonl or DEFAULT_CONVERGENCE_TRACE_HISTORY_PATH
    )
    convergence_anomaly = _read_json(convergence_anomaly_json or DEFAULT_CONVERGENCE_ANOMALY_PATH)
    convergence_drift_forecast = _read_json(
        convergence_drift_forecast_json or DEFAULT_CONVERGENCE_DRIFT_FORECAST_PATH
    )
    convergence_drift_history = _read_jsonl(
        convergence_drift_history_jsonl or DEFAULT_CONVERGENCE_DRIFT_HISTORY_PATH
    )
    convergence_self_heal = _read_json(convergence_self_heal_json or DEFAULT_CONVERGENCE_SELF_HEAL_PATH)
    convergence_self_heal_applied = _read_json(
        convergence_self_heal_applied_json or DEFAULT_CONVERGENCE_SELF_HEAL_APPLIED_PATH
    )
    convergence_self_heal_outcome = _read_json(
        convergence_self_heal_outcome_json or DEFAULT_CONVERGENCE_SELF_HEAL_OUTCOME_PATH
    )
    convergence_self_heal_policy = _read_json(
        convergence_self_heal_policy_json or DEFAULT_CONVERGENCE_SELF_HEAL_POLICY_PATH
    )
    convergence_parallel_civ_insight = _read_json(
        convergence_parallel_civilization_insight_json or DEFAULT_CONVERGENCE_PARALLEL_CIV_INSIGHT_PATH
    )
    convergence_parallel_civ_insight_trend = _read_json(
        convergence_parallel_civilization_insight_trend_json or DEFAULT_CONVERGENCE_PARALLEL_CIV_INSIGHT_TREND_PATH
    )
    convergence_parallel_multi_compare = _read_json(
        convergence_parallel_multi_compare_json or DEFAULT_CONVERGENCE_PARALLEL_MULTI_COMPARE_PATH
    )
    convergence_parallel_civ_gene = _read_json(
        convergence_parallel_civilization_gene_json or DEFAULT_CONVERGENCE_PARALLEL_CIV_GENE_PATH
    )
    parallel_outputs_history = _read_jsonl(
        parallel_outputs_history_jsonl or DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH
    )
    trend_days = _to_int(window_days, 7)
    if trend_days not in (7, 30):
        trend_days = 7
    parallel_integration_trend = _build_parallel_integration_trend(parallel_outputs_history, days=trend_days)
    scheduler_alerts = _read_json(scheduler_alerts_json or DEFAULT_SCHEDULER_ALERTS_PATH)
    scheduler_alerts_history = _read_jsonl(scheduler_alerts_history_jsonl or DEFAULT_SCHEDULER_ALERTS_HISTORY_PATH)
    history_validator_report = _read_json(history_validator_report_json or DEFAULT_HISTORY_VALIDATOR_REPORT_PATH)
    alert_precision_summary = _read_json(alert_precision_summary_json or DEFAULT_ALERT_PRECISION_SUMMARY_PATH)
    auto_thresholds = _read_json(auto_thresholds_json or DEFAULT_AUTO_THRESHOLDS_PATH)
    auto_threshold_report = _read_json(auto_threshold_report_json or DEFAULT_AUTO_THRESHOLD_REPORT_PATH)
    gene_thresholds = _load_gene_thresholds(gene_threshold_json or DEFAULT_GENE_THRESHOLD_PATH)
    convergence_stability_kpi = _build_convergence_stability_kpi(convergence_trace)
    convergence_stability_trend = _build_convergence_stability_trend(convergence_trace_history, days=7)
    conv_trend_stability = convergence_stability_trend.get("stability", [])
    conv_trend_final_quality = convergence_stability_trend.get("final_quality", [])
    conv_latest_stability = _to_float(conv_trend_stability[-1], 0.0) if conv_trend_stability else 0.0
    conv_avg_stability = (
        sum(_to_float(x, 0.0) for x in conv_trend_stability) / float(len(conv_trend_stability))
        if conv_trend_stability
        else 0.0
    )
    conv_latest_final_quality = _to_float(conv_trend_final_quality[-1], 0.0) if conv_trend_final_quality else 0.0
    conv_anomaly_status = str(convergence_anomaly.get("status", "OK"))
    if conv_anomaly_status == "Critical":
        conv_anomaly_class = "ng"
    elif conv_anomaly_status == "Warning":
        conv_anomaly_class = "warn"
    else:
        conv_anomaly_class = "ok"
    conv_anomaly_reasons = convergence_anomaly.get("reasons", [])
    if not isinstance(conv_anomaly_reasons, list):
        conv_anomaly_reasons = []
    conv_anomaly_reasons_text = ", ".join(str(x) for x in conv_anomaly_reasons) if conv_anomaly_reasons else "-"
    conv_anomaly_instant_drop = bool(convergence_anomaly.get("instant_drop", False))
    conv_anomaly_downward_trend = bool(convergence_anomaly.get("downward_trend", False))
    conv_anomaly_component = (
        convergence_anomaly.get("component_anomaly", {})
        if isinstance(convergence_anomaly.get("component_anomaly"), dict)
        else {}
    )
    conv_drift_likelihood = _to_float(convergence_drift_forecast.get("likelihood", 0.0), 0.0)
    conv_drift_level = str(convergence_drift_forecast.get("level", "Low"))
    if conv_drift_level == "High":
        conv_drift_class = "ng"
    elif conv_drift_level == "Medium":
        conv_drift_class = "warn"
    else:
        conv_drift_class = "ok"
    conv_drift_drivers = convergence_drift_forecast.get("drivers", [])
    if not isinstance(conv_drift_drivers, list):
        conv_drift_drivers = []
    conv_drift_drivers_text = ", ".join(str(x) for x in conv_drift_drivers) if conv_drift_drivers else "-"
    conv_drift_trend = _build_convergence_drift_trend(convergence_drift_history, days=7)
    conv_drift_values = conv_drift_trend.get("likelihood", [])
    conv_drift_latest = _to_float(conv_drift_values[-1], 0.0) if conv_drift_values else 0.0
    conv_drift_avg_7d = (
        sum(_to_float(x, 0.0) for x in conv_drift_values) / float(len(conv_drift_values))
        if conv_drift_values
        else 0.0
    )
    conv_drift_slope_7d = (
        (_to_float(conv_drift_values[-1], 0.0) - _to_float(conv_drift_values[0], 0.0))
        / float(max(1, len(conv_drift_values) - 1))
        if len(conv_drift_values) >= 2
        else 0.0
    )
    if conv_drift_slope_7d > 0.12:
        conv_drift_velocity_text = "high_risk_acceleration"
        conv_drift_velocity_class = "ng"
    elif conv_drift_slope_7d > 0.07:
        conv_drift_velocity_text = "acceleration_detected"
        conv_drift_velocity_class = "warn"
    else:
        conv_drift_velocity_text = "normal"
        conv_drift_velocity_class = "ok"
    conv_sh_triggered = bool(convergence_self_heal.get("triggered", False))
    conv_sh_action = str(convergence_self_heal.get("action", "none"))
    conv_sh_severity = str(convergence_self_heal.get("severity", "none"))
    conv_sh_reasons = convergence_self_heal.get("reasons", [])
    if not isinstance(conv_sh_reasons, list):
        conv_sh_reasons = []
    conv_sh_reasons_text = ", ".join(str(x) for x in conv_sh_reasons) if conv_sh_reasons else "-"
    if conv_sh_severity == "high":
        conv_sh_class = "ng"
    elif conv_sh_severity == "medium":
        conv_sh_class = "warn"
    else:
        conv_sh_class = "ok"
    conv_sh_applied = (
        convergence_self_heal_applied.get("applied", {})
        if isinstance(convergence_self_heal_applied.get("applied"), dict)
        else {}
    )
    conv_sh_applied_rerun = bool(conv_sh_applied.get("rerun_converge_v01", False))
    conv_sh_applied_reset = bool(conv_sh_applied.get("reset_filter_weights", False))
    conv_sh_applied_boost = _to_int(conv_sh_applied.get("heal_depth_boost", 0), 0)
    conv_sh_applied_max_retry = _to_int(conv_sh_applied.get("max_retries_per_task", 1), 1)
    conv_sh_outcome = str(convergence_self_heal_outcome.get("outcome", "not_triggered"))
    if conv_sh_outcome == "success":
        conv_sh_outcome_class = "ok"
    elif conv_sh_outcome == "partial":
        conv_sh_outcome_class = "warn"
    elif conv_sh_outcome == "failure":
        conv_sh_outcome_class = "ng"
    else:
        conv_sh_outcome_class = "ok"
    conv_sh_outcome_delta = (
        convergence_self_heal_outcome.get("delta", {})
        if isinstance(convergence_self_heal_outcome.get("delta"), dict)
        else {}
    )
    conv_sh_outcome_like_delta = _to_float(conv_sh_outcome_delta.get("likelihood", 0.0), 0.0)
    conv_sh_outcome_level_delta = _to_int(conv_sh_outcome_delta.get("level_score", 0), 0)
    conv_sh_outcome_anomaly_delta = _to_int(conv_sh_outcome_delta.get("anomaly_score", 0), 0)
    conv_sh_policy = (
        convergence_self_heal_policy.get("recommended_policy", {})
        if isinstance(convergence_self_heal_policy.get("recommended_policy"), dict)
        else {}
    )
    conv_sh_policy_summary = (
        convergence_self_heal_policy.get("effectiveness_summary", {})
        if isinstance(convergence_self_heal_policy.get("effectiveness_summary"), dict)
        else {}
    )
    conv_sh_policy_depth_bias = _to_float(conv_sh_policy.get("depth_boost_bias", 0.0), 0.0)
    conv_sh_policy_reset_pref = _to_float(conv_sh_policy.get("reset_preference", 0.0), 0.0)
    conv_sh_policy_rerun_prio = _to_float(conv_sh_policy.get("rerun_priority", 0.0), 0.0)
    conv_sh_policy_guard_depth = _to_int(conv_sh_policy.get("guard_max_depth_boost", 0), 0)
    conv_sh_policy_over_treatment = str(convergence_self_heal_policy.get("over_treatment_risk", "low"))
    conv_sh_policy_sample_count = _to_int(convergence_self_heal_policy.get("sample_count", 0), 0)
    conv_sh_policy_overall_success = _to_float(conv_sh_policy_summary.get("overall_success", 0.0), 0.0)
    conv_sh_policy_patterns = convergence_self_heal_policy.get("detected_patterns", [])
    if not isinstance(conv_sh_policy_patterns, list):
        conv_sh_policy_patterns = []
    conv_sh_policy_pattern = str(conv_sh_policy_patterns[0]) if conv_sh_policy_patterns else "-"
    conv_civ_status = str(convergence_parallel_civ_insight.get("status", "unknown"))
    conv_civ_flags = (
        convergence_parallel_civ_insight.get("flags", [])
        if isinstance(convergence_parallel_civ_insight.get("flags"), list)
        else []
    )
    conv_civ_recommendation = str(convergence_parallel_civ_insight.get("recommendation", "-"))
    conv_civ_metrics = (
        convergence_parallel_civ_insight.get("metrics", {})
        if isinstance(convergence_parallel_civ_insight.get("metrics"), dict)
        else {}
    )
    conv_civ_generation = _to_int(conv_civ_metrics.get("generation", 0), 0)
    conv_civ_population = _to_int(conv_civ_metrics.get("population_size", 0), 0)
    conv_civ_diversity = _to_float(conv_civ_metrics.get("diversity_ratio", 0.0), 0.0)
    conv_civ_dominance = _to_float(conv_civ_metrics.get("dominance_gap", 0.0), 0.0)
    conv_civ_newborn = _to_float(conv_civ_metrics.get("newborn_ratio", 0.0), 0.0)
    conv_civ_flags_text = ", ".join(str(x) for x in conv_civ_flags) if conv_civ_flags else "-"
    if conv_civ_status == "critical":
        conv_civ_class = "critical"
    elif conv_civ_status == "watch":
        conv_civ_class = "warning"
    elif conv_civ_status == "healthy":
        conv_civ_class = "ok"
    else:
        conv_civ_class = ""
    conv_civ_trend_flags = (
        convergence_parallel_civ_insight_trend.get("trend_flags", [])
        if isinstance(convergence_parallel_civ_insight_trend.get("trend_flags"), list)
        else []
    )
    conv_civ_trend_flags_text = ", ".join(str(x) for x in conv_civ_trend_flags) if conv_civ_trend_flags else "-"
    conv_civ_trend_latest = (
        convergence_parallel_civ_insight_trend.get("latest", {})
        if isinstance(convergence_parallel_civ_insight_trend.get("latest"), dict)
        else {}
    )
    conv_civ_trend_avg = (
        convergence_parallel_civ_insight_trend.get("avg_7d", {})
        if isinstance(convergence_parallel_civ_insight_trend.get("avg_7d"), dict)
        else {}
    )
    conv_civ_trend_slopes = (
        convergence_parallel_civ_insight_trend.get("slopes_7d", {})
        if isinstance(convergence_parallel_civ_insight_trend.get("slopes_7d"), dict)
        else {}
    )
    conv_civ_trend_data = (
        convergence_parallel_civ_insight_trend.get("trend", {})
        if isinstance(convergence_parallel_civ_insight_trend.get("trend"), dict)
        else {}
    )
    conv_civ_trend_adjustments = (
        convergence_parallel_civ_insight_trend.get("trend_adjustments", {})
        if isinstance(convergence_parallel_civ_insight_trend.get("trend_adjustments"), dict)
        else {}
    )
    conv_civ_trend_sample_count = _to_int(convergence_parallel_civ_insight_trend.get("sample_count", 0), 0)
    conv_civ_trend_latest_stability = _to_float(conv_civ_trend_latest.get("overall_stability", 0.0), 0.0)
    conv_civ_trend_avg_stability = _to_float(conv_civ_trend_avg.get("overall_stability", 0.0), 0.0)
    conv_civ_trend_slope_stability = _to_float(conv_civ_trend_slopes.get("overall_stability", 0.0), 0.0)
    conv_civ_trend_collapse_risk = _to_float(convergence_parallel_civ_insight_trend.get("collapse_risk", 0.0), 0.0)
    conv_civ_trend_mode = str(conv_civ_trend_adjustments.get("mode", "normal"))
    conv_civ_trend_depth_limit = _to_int(conv_civ_trend_adjustments.get("depth_limit", 0), 0)
    conv_civ_trend_reset_boost = _to_float(conv_civ_trend_adjustments.get("reset_boost", 0.0), 0.0)
    conv_civ_trend_branch_bias = str(conv_civ_trend_adjustments.get("branch_bias", "balanced"))
    if "divergence" in conv_civ_trend_flags:
        conv_civ_trend_class = "critical"
    elif "risk_up" in conv_civ_trend_flags or "stability_down" in conv_civ_trend_flags:
        conv_civ_trend_class = "warning"
    elif "stabilizing" in conv_civ_trend_flags:
        conv_civ_trend_class = "ok"
    else:
        conv_civ_trend_class = ""
    if conv_civ_trend_collapse_risk >= 0.8:
        conv_civ_trend_class = "critical"
    elif conv_civ_trend_collapse_risk >= 0.6 and conv_civ_trend_class not in {"critical"}:
        conv_civ_trend_class = "warning"
    parallel_integration_merges = parallel_integration_trend.get("integration_merges", [])
    parallel_integration_pre = parallel_integration_trend.get("pre_group_count", [])
    parallel_integration_post = parallel_integration_trend.get("group_count", [])
    parallel_integration_mean = parallel_integration_trend.get("centroid_distance_mean_avg", [])
    parallel_integration_std = parallel_integration_trend.get("centroid_distance_std_avg", [])
    pin_latest_merges = _to_int(parallel_integration_merges[-1], 0) if parallel_integration_merges else 0
    pin_latest_pre = _to_int(parallel_integration_pre[-1], 0) if parallel_integration_pre else 0
    pin_latest_post = _to_int(parallel_integration_post[-1], 0) if parallel_integration_post else 0
    pin_latest_delta = pin_latest_pre - pin_latest_post
    pin_avg_merges = (
        sum(_to_float(x, 0.0) for x in parallel_integration_merges) / float(len(parallel_integration_merges))
        if parallel_integration_merges
        else 0.0
    )
    pin_latest_mean = _to_float(parallel_integration_mean[-1], 0.0) if parallel_integration_mean else 0.0
    pin_latest_std = _to_float(parallel_integration_std[-1], 0.0) if parallel_integration_std else 0.0
    gen1_merge_spike = bool(scheduler_alerts.get("merge_spike", False))
    gen1_std_spike = bool(scheduler_alerts.get("std_spike", False))
    gen1_missing_history = bool(scheduler_alerts.get("missing_history", False))
    gen1_alert_triggered = bool(scheduler_alerts.get("alert_triggered", False))
    gen1_alert_class = "ng" if gen1_alert_triggered else "ok"
    gen1_metrics = scheduler_alerts.get("metrics", {}) if isinstance(scheduler_alerts.get("metrics"), dict) else {}
    gen1_merge_delta_ratio = _to_float(gen1_metrics.get("merge_delta_ratio", 0.0), 0.0)
    gen1_std_zscore = _to_float(gen1_metrics.get("std_zscore", 0.0), 0.0)
    gen1_missing_count = _to_int(history_validator_report.get("missing_count", 0), 0)
    gen1_window_days = _to_int(scheduler_alerts.get("window_days", trend_days), trend_days)
    gen1_precision_rate = _to_float(alert_precision_summary.get("false_positive_rate", 0.0), 0.0)
    gen1_precision_eval = _to_int(alert_precision_summary.get("evaluated_alerts", 0), 0)
    gen1_precision_class = "ok" if gen1_precision_rate < 0.10 else ("warn" if gen1_precision_rate < 0.20 else "ng")
    gen1_alert_history_count = len([r for r in scheduler_alerts_history if isinstance(r, dict)])
    gen2_merge_threshold = _to_float(auto_thresholds.get("merge_spike_ratio_threshold", 0.5), 0.5)
    gen2_std_threshold = _to_float(auto_thresholds.get("std_spike_sigma_threshold", 2.0), 2.0)
    gen2_skip = bool(auto_thresholds.get("skip_tuning", True))
    gen2_tuned = bool(auto_thresholds.get("tuned", False))
    gen2_reason = str(auto_thresholds.get("reason", auto_threshold_report.get("reason", "-")))
    gen2_missing_count = _to_int(auto_threshold_report.get("history_missing_count", gen1_missing_count), gen1_missing_count)
    gen2_status_class = "warn" if gen2_skip else ("ok" if gen2_tuned else "ng")
    gen2_last_ts = str(auto_thresholds.get("timestamp", auto_threshold_report.get("timestamp", "-")))
    conv_multi_winner = (
        convergence_parallel_multi_compare.get("winner", {})
        if isinstance(convergence_parallel_multi_compare.get("winner"), dict)
        else {}
    )
    conv_multi_profiles = (
        convergence_parallel_multi_compare.get("profiles", [])
        if isinstance(convergence_parallel_multi_compare.get("profiles"), list)
        else []
    )
    conv_multi_winner_profile = str(conv_multi_winner.get("profile", "-")) or "-"
    conv_multi_winner_composite = _to_float(conv_multi_winner.get("composite_score", 0.0), 0.0)
    conv_multi_winner_selected = _to_float(conv_multi_winner.get("selected_score", 0.0), 0.0)
    conv_multi_sample_count = len(conv_multi_profiles)
    conv_multi_sorted = sorted(
        [p for p in conv_multi_profiles if isinstance(p, dict)],
        key=lambda p: _to_float(p.get("composite_score", 0.0), 0.0),
        reverse=True,
    )
    conv_multi_second = _to_float(conv_multi_sorted[1].get("composite_score", 0.0), 0.0) if len(conv_multi_sorted) >= 2 else 0.0
    conv_multi_margin = conv_multi_winner_composite - conv_multi_second
    if conv_multi_margin >= 0.15:
        conv_multi_confidence = "high"
    elif conv_multi_margin >= 0.05:
        conv_multi_confidence = "medium"
    else:
        conv_multi_confidence = "low"
    conv_multi_winner_status = str(conv_multi_winner.get("insight_status", "-")) or "-"
    conv_multi_winner_flags = "-"
    conv_multi_winner_contrib = (
        conv_multi_winner.get("winner_contributions", {})
        if isinstance(conv_multi_winner.get("winner_contributions"), dict)
        else {}
    )
    for p in conv_multi_sorted:
        if str(p.get("profile", "")) == conv_multi_winner_profile:
            flags = p.get("insight_flags", [])
            if isinstance(flags, list) and flags:
                conv_multi_winner_flags = ", ".join(str(x) for x in flags[:3])
            if not conv_multi_winner_contrib and isinstance(p.get("winner_contributions"), dict):
                conv_multi_winner_contrib = p.get("winner_contributions", {})
            break
    conv_multi_policy_net = _to_float(conv_multi_winner_contrib.get("policy_net", 0.0), 0.0)
    conv_multi_evolution_net = _to_float(conv_multi_winner_contrib.get("evolution_net", 0.0), 0.0)
    conv_multi_civ_trend_net = _to_float(conv_multi_winner_contrib.get("civilization_trend_net", 0.0), 0.0)
    conv_multi_driver_affinity_net = _to_float(conv_multi_winner_contrib.get("driver_affinity_net", 0.0), 0.0)
    conv_multi_reason = (
        f"winner {conv_multi_winner_profile}: composite={conv_multi_winner_composite:.3f}, "
        f"margin={conv_multi_margin:+.3f}, status={conv_multi_winner_status}, "
        f"flags={conv_multi_winner_flags}"
    )
    conv_multi_reason_detail = (
        "driver_contrib: "
        f"policy={conv_multi_policy_net:+.3f}, "
        f"evolution={conv_multi_evolution_net:+.3f}, "
        f"civilization_trend={conv_multi_civ_trend_net:+.3f}, "
        f"driver_affinity={conv_multi_driver_affinity_net:+.3f}"
    )
    if conv_multi_winner_composite >= 0.85:
        conv_multi_class = "ok"
    elif conv_multi_winner_composite >= 0.65:
        conv_multi_class = "warning"
    else:
        conv_multi_class = "critical"
    conv_gene_winner_profile = str(convergence_parallel_civ_gene.get("winner_profile", "-")) or "-"
    conv_gene_dom = (
        convergence_parallel_civ_gene.get("dominant_gene", {})
        if isinstance(convergence_parallel_civ_gene.get("dominant_gene"), dict)
        else {}
    )
    conv_gene_dom_name = str(conv_gene_dom.get("gene", "-")) or "-"
    conv_gene_dom_value = _to_float(conv_gene_dom.get("value", 0.0), 0.0)
    conv_gene_summary = (
        convergence_parallel_civ_gene.get("contribution_summary", {})
        if isinstance(convergence_parallel_civ_gene.get("contribution_summary"), dict)
        else {}
    )
    conv_gene_stability_idx = _to_float(conv_gene_summary.get("stability_index", 0.0), 0.0)
    conv_gene_traits = (
        convergence_parallel_civ_gene.get("trait_signature", [])
        if isinstance(convergence_parallel_civ_gene.get("trait_signature"), list)
        else []
    )
    conv_gene_traits_text = ", ".join(str(x) for x in conv_gene_traits[:4]) if conv_gene_traits else "-"
    conv_gene_explanation = str(convergence_parallel_civ_gene.get("explanation", "-")) or "-"
    if conv_gene_stability_idx >= 0.75:
        conv_gene_class = "ok"
    elif conv_gene_stability_idx >= 0.5:
        conv_gene_class = "warning"
    else:
        conv_gene_class = "critical"
    conv_sh_policy_drivers = (
        convergence_self_heal_policy.get("driver_policy", {})
        if isinstance(convergence_self_heal_policy.get("driver_policy"), dict)
        else {}
    )
    conv_sh_policy_top_driver = "-"
    if conv_sh_policy_drivers:
        top = max(
            conv_sh_policy_drivers.items(),
            key=lambda kv: _to_int((kv[1] if isinstance(kv[1], dict) else {}).get("sample_count", 0), 0),
        )
        conv_sh_policy_top_driver = str(top[0])
    github_sync_history = _read_jsonl(github_sync_history_jsonl or DEFAULT_GITHUB_SYNC_HISTORY_PATH)
    cal_days = _to_int(calendar_days, 30)
    if cal_days <= 0:
        cal_days = 30
    snapshot_sync_meta = _load_snapshot_sync_meta(
        snapshot_store_dir or DEFAULT_SNAPSHOT_STORE_DIR,
        github_sync_result_json or DEFAULT_GITHUB_SYNC_RESULT_PATH,
    )
    github_sync_trend = _build_github_sync_trend(github_sync_history, days=7)

    tasks = status.get("tasks", []) if isinstance(status.get("tasks"), list) else []
    attempts = heal.get("retry_attempts", []) if isinstance(heal.get("retry_attempts"), list) else []
    changes = plan.get("proposed_changes", []) if isinstance(plan.get("proposed_changes"), list) else []

    summary = status.get("summary", {}) if isinstance(status.get("summary"), dict) else {}
    heal_summary = heal.get("summary", {}) if isinstance(heal.get("summary"), dict) else {}
    plan_inputs = plan.get("inputs", {}) if isinstance(plan.get("inputs"), dict) else {}
    decision_trace = plan.get("decision_trace", {}) if isinstance(plan.get("decision_trace"), dict) else {}
    trace_weights = decision_trace.get("weights", {}) if isinstance(decision_trace.get("weights"), dict) else {}
    trace_components = decision_trace.get("components", {}) if isinstance(decision_trace.get("components"), dict) else {}
    trace_weight_update = (
        decision_trace.get("weight_update", {}) if isinstance(decision_trace.get("weight_update"), dict) else {}
    )
    trace_causal_estimator = (
        decision_trace.get("causal_credit_estimator", {})
        if isinstance(decision_trace.get("causal_credit_estimator"), dict)
        else {}
    )
    trace_weighted_score = _to_float(decision_trace.get("weighted_score", 0.0), 0.0)
    trace_final_shift = _to_int(decision_trace.get("final_shift_minutes", 0), 0)
    trace_reason = str(decision_trace.get("reason", ""))
    apply_summary = apply_result.get("summary", {}) if isinstance(apply_result.get("summary"), dict) else {}
    guard = apply_result.get("guard", {}) if isinstance(apply_result.get("guard"), dict) else {}
    history_insight = _history_insight(history)
    trace_series = _build_trace_series(history)
    weight_series = _build_weight_series(history)
    alpha_series = _build_alpha_series(history)
    mini_trace_series = _build_mini_trace_series(mini_trace)
    mini_feedback_series = _build_mini_feedback_series(history)
    evolution_series = _build_evolution_series(history)
    reasoning_mode_heatmap = _build_reasoning_mode_heatmap(history)
    reasoning_mode_transition_matrix = _build_reasoning_mode_transition_matrix(history)
    zero_drift_kpis = _build_zero_drift_kpis(history)
    zero_drift_rate_correlation = _build_zero_drift_rate_correlation(history)
    zero_inference_kpis = _build_zero_inference_kpis(history, plan_inputs, decision_trace)
    zero_inference_compare = _build_zero_inference_compare(history)
    rate_reason_data = _extract_rate_reason(history)
    causal_influence = _build_causal_influence_data(history)
    causal_credit_summary = _build_causal_credit_summary(causal_credit_rows)
    causal_evolution_map = _build_causal_evolution_map(causal_evolution_rows, history, days=7)
    causal_estimator_trend = _build_causal_estimator_trend(history, days=7)
    causal_lag = _build_causal_lag_correlations(history)
    flip_negative_7d = _build_flip_negative_kpis_7d(history)
    mini_health_errors = mini_trace_health.get("errors", [])
    mini_health_warnings = mini_trace_health.get("warnings", [])
    mini_health_stats = mini_trace_health.get("stats", {}) if isinstance(mini_trace_health.get("stats"), dict) else {}
    mini_health_ts = str(mini_trace_health.get("timestamp", "-"))
    mini_health_ok = bool(mini_trace_health.get("ok", False))
    if isinstance(mini_health_errors, list) and len(mini_health_errors) > 0:
        mini_health_class = "ng"
    elif isinstance(mini_health_warnings, list) and len(mini_health_warnings) > 0:
        mini_health_class = "warn"
    elif mini_health_ok:
        mini_health_class = "ok"
    else:
        mini_health_class = "warn"
    mini_feedback_applied = bool(mini_feedback.get("applied", False))
    mini_feedback_beta = _to_float(mini_feedback.get("beta", 0.0), 0.0)
    mini_feedback_guard = mini_feedback.get("guard_reasons", [])
    if not isinstance(mini_feedback_guard, list):
        mini_feedback_guard = []
    mini_feedback_inputs = mini_feedback.get("inputs", {}) if isinstance(mini_feedback.get("inputs"), dict) else {}
    mini_feedback_comp = (
        mini_feedback.get("mini_success_components", {})
        if isinstance(mini_feedback.get("mini_success_components"), dict)
        else {}
    )
    mini_feedback_delta = (
        ((mini_feedback.get("weight_update") or {}).get("delta", {}))
        if isinstance(mini_feedback.get("weight_update"), dict)
        else {}
    )
    mini_feedback_source_summary = (
        mini_feedback.get("law_template_source_summary", {})
        if isinstance(mini_feedback.get("law_template_source_summary"), dict)
        else {}
    )
    mini_feedback_template_source = str(mini_feedback_source_summary.get("latest_source", "internal"))
    mini_feedback_template_external_ratio = _to_float(mini_feedback_source_summary.get("external_ratio", 0.0), 0.0)
    mini_feedback_template_counts = (
        mini_feedback_source_summary.get("counts", {})
        if isinstance(mini_feedback_source_summary.get("counts"), dict)
        else {}
    )
    mini_feedback_sensor_stability = (
        mini_feedback.get("sensor_stability", {}) if isinstance(mini_feedback.get("sensor_stability"), dict) else {}
    )
    mini_feedback_sensor_latest = _to_float(mini_feedback_sensor_stability.get("latest", 0.0), 0.0)
    mini_feedback_sensor_avg_7d = _to_float(mini_feedback_sensor_stability.get("avg_7d", 0.0), 0.0)
    mini_feedback_sensor_min = _to_float(mini_feedback_sensor_stability.get("min", 0.0), 0.0)
    mini_feedback_sensor_max = _to_float(mini_feedback_sensor_stability.get("max", 0.0), 0.0)
    mini_feedback_sensor_count = _to_int(mini_feedback_sensor_stability.get("count", 0), 0)
    evo_mode = str(evolution_control.get("mode", "normal"))
    evo_speed = str(evolution_control.get("evolution_speed", "normal"))
    evo_speed_reason = _sort_evolution_speed_reason(evolution_control.get("evolution_speed_reason", ""))
    evo_profile = str(evolution_control.get("profile", "balanced"))
    evo_freeze = bool(evolution_control.get("freeze", False))
    evo_reason = str(evolution_control.get("reason", ""))
    evo_targets = evolution_control.get("targets", {}) if isinstance(evolution_control.get("targets"), dict) else {}
    evo_signals = evolution_control.get("signals", {}) if isinstance(evolution_control.get("signals"), dict) else {}
    evo_speed_reason_flip_level = str(
        evo_signals.get("evolution_speed_reason_flip_level", "flip_freq_lv0")
    )
    evo_trend = evolution_control.get("trend", {}) if isinstance(evolution_control.get("trend"), dict) else {}
    evo_risk_flags = evolution_control.get("risk_flags", [])
    if not isinstance(evo_risk_flags, list):
        evo_risk_flags = []
    evo_law_dependency = str(evo_trend.get("law_dependency", "internal-stable"))
    evo_reasoning_stability = str(evo_trend.get("reasoning_stability", "high"))
    evo_external_ratio_today = _to_float(evo_signals.get("law_template_external_ratio_today", 0.0), 0.0)
    evo_external_ratio_7d = _to_float(evo_signals.get("law_template_external_ratio_7d_avg", 0.0), 0.0)
    evo_external_ratio_14d = _to_float(evo_signals.get("law_template_external_ratio_14d_avg", 0.0), 0.0)
    evo_reasoning_stability_latest = _to_float(evo_signals.get("reasoning_stability_latest", 0.0), 0.0)
    evo_reasoning_stability_avg_7d = _to_float(evo_signals.get("reasoning_stability_avg_7d", 0.0), 0.0)
    evo_rule_update_rate = _to_float(evo_targets.get("rule_update_rate", 1.0), 1.0)
    evo_rule_update_rate_reason = str(evo_signals.get("rule_update_rate_reason", ""))
    evo_causal_rate_factor = _to_float(evo_signals.get("causal_rate_factor", 1.0), 1.0)
    evo_causal_rate_reason = str(evo_signals.get("causal_rate_reason", ""))
    evo_causal_speed_factor = _to_float(evo_signals.get("causal_speed_factor", 1.0), 1.0)
    evo_causal_speed_reason = str(evo_signals.get("causal_speed_reason", ""))
    evo_causal_evolution_bias = _to_float(evo_signals.get("causal_evolution_bias", 0.0), 0.0)
    evo_causal_vector = evo_signals.get("causal_vector", {}) if isinstance(evo_signals.get("causal_vector"), dict) else {}
    evo_causal_bias_run_length = _to_int(evo_signals.get("causal_bias_run_length", 0), 0)
    evo_causal_bias_flip = str(evo_signals.get("causal_bias_flip", "none"))
    evo_flip_negative_count_7d = _to_int(evo_signals.get("flip_negative_count_7d", 0), 0)
    evo_flip_negative_ratio_7d = _to_float(evo_signals.get("flip_negative_ratio_7d", 0.0), 0.0)
    evo_flip_negative_level_7d = _to_int(evo_signals.get("causal_flip_slowdown_level", 0), 0)
    evo_causal_speed_drop_streak = _to_int(evo_signals.get("causal_speed_drop_streak", 0), 0)
    evo_causal_vector_inversion_count = _to_int(evo_signals.get("causal_vector_inversion_count", 0), 0)
    evo_causal_flip_slowdown_applied = bool(evo_signals.get("causal_flip_slowdown_applied", False))
    evo_lag_score_stability = _to_float(evo_signals.get("lag_score_stability", 0.0), 0.0)
    evo_lag_delta_drift = _to_float(evo_signals.get("lag_delta_drift", 0.0), 0.0)
    evo_lag_stability_rate = _to_float(evo_signals.get("lag_stability_rate", 0.0), 0.0)
    evo_causal_effect_score_stability = _to_float(evo_signals.get("causal_effect_score_stability", 0.0), 0.0)
    evo_causal_effect_delta_drift = _to_float(evo_signals.get("causal_effect_delta_drift", 0.0), 0.0)
    evo_causal_effect_stability_rate = _to_float(evo_signals.get("causal_effect_stability_rate", 0.0), 0.0)
    evo_causal_confidence_latest = _to_float(evo_signals.get("causal_confidence_latest", 0.2), 0.2)
    evo_causal_confidence_avg_7d = _to_float(evo_signals.get("causal_confidence_avg_7d", 0.2), 0.2)
    evo_law_source_latest = str(evo_signals.get("law_template_source_latest", "internal"))
    evo_spike = "law_template_external_spike" in evo_risk_flags
    evo_reasoning_instability = "reasoning_instability" in evo_risk_flags
    evo_causal_bias_negative_run = "causal_bias_negative_run" in evo_risk_flags
    evo_causal_bias_flip_negative = "causal_bias_flip_negative" in evo_risk_flags
    evo_causal_speed_drop = "causal_speed_drop" in evo_risk_flags
    evo_causal_vector_inversion = "causal_vector_inversion" in evo_risk_flags
    evo_causal_flip_negative_high_frequency = "causal_flip_negative_high_frequency" in evo_risk_flags
    profile_class = _profile_css_class(evo_profile)
    profile_changes_kpi = _build_profile_change_kpi_html(history, limit=3)
    profile_changes_timeline = _build_profile_change_timeline_html(history, limit=3)
    pd_selected = parallel_decision_v02.get("selected", {})
    if not isinstance(pd_selected, dict):
        pd_selected = {}
    pd_ranked = parallel_decision_v02.get("ranked", [])
    if not isinstance(pd_ranked, list):
        pd_ranked = []
    pd_quality = parallel_decision_v02.get("snapshot_quality", {})
    if not isinstance(pd_quality, dict):
        pd_quality = {}
    pd_quality_summary = _summarize_parallel_snapshot_quality(pd_quality)
    pd_meta = parallel_decision_v02.get("meta", {})
    if not isinstance(pd_meta, dict):
        pd_meta = {}
    pd3_selected = parallel_decision_v03.get("selected", parallel_decision_v03.get("selected_proposal", {}))
    if not isinstance(pd3_selected, dict):
        pd3_selected = {"id": str(parallel_decision_v03.get("selected_proposal", "-")), "score": 0.0}
    pd3_ranked = parallel_decision_v03.get("ranked_proposals", parallel_decision_v03.get("ranked", []))
    if not isinstance(pd3_ranked, list):
        pd3_ranked = []
    pd3_quality = parallel_decision_v03.get("snapshot_quality", {})
    if not isinstance(pd3_quality, dict):
        pd3_quality = {}
    pd3_quality_summary = _summarize_parallel_snapshot_quality(pd3_quality)
    pd3_meta = parallel_decision_v03.get("meta", {})
    if not isinstance(pd3_meta, dict):
        pd3_meta = {}
    pd3_weights_before = parallel_decision_v03.get("weights_before", {})
    if not isinstance(pd3_weights_before, dict):
        pd3_weights_before = {}
    pd3_weights_after = parallel_decision_v03.get("weights_after", {})
    if not isinstance(pd3_weights_after, dict):
        pd3_weights_after = {}
    pd3_alpha_before = _to_float(pd3_weights_before.get("alpha", 0.0), 0.0)
    pd3_beta_before = _to_float(pd3_weights_before.get("beta", 0.0), 0.0)
    pd3_gamma_before = _to_float(pd3_weights_before.get("gamma", 0.0), 0.0)
    pd3_alpha_after = _to_float(pd3_weights_after.get("alpha", 0.0), 0.0)
    pd3_beta_after = _to_float(pd3_weights_after.get("beta", 0.0), 0.0)
    pd3_gamma_after = _to_float(pd3_weights_after.get("gamma", 0.0), 0.0)
    pd3_delta_alpha = pd3_alpha_after - pd3_alpha_before
    pd3_delta_beta = pd3_beta_after - pd3_beta_before
    pd3_delta_gamma = pd3_gamma_after - pd3_gamma_before
    pd3_weight_trend = _build_parallel_decision_weight_trend(parallel_decision_history, days=7)
    pd3_corr_kpis = _build_parallel_decision_corr_kpis(pd3_weight_trend)
    pd5_auto_lr = parallel_decision_v05.get("auto_lr", {})
    if not isinstance(pd5_auto_lr, dict):
        pd5_auto_lr = {}
    pd5_used_lr = pd5_auto_lr.get("used_lr", {})
    if not isinstance(pd5_used_lr, dict):
        pd5_used_lr = {}
    pd5_prev_lr = pd5_auto_lr.get("prev_lr", {})
    if not isinstance(pd5_prev_lr, dict):
        pd5_prev_lr = {}
    pd5_raw_lr = pd5_auto_lr.get("raw_lr", {})
    if not isinstance(pd5_raw_lr, dict):
        pd5_raw_lr = {}
    pd5_corr_alpha = _to_float(pd5_auto_lr.get("corr_alpha_stability", 0.0), 0.0)
    pd5_corr_beta = _to_float(pd5_auto_lr.get("corr_beta_drift", 0.0), 0.0)
    pd5_corr_gamma = _to_float(pd5_auto_lr.get("corr_gamma_risk", 0.0), 0.0)
    pd5_phase = parallel_decision_v05.get("phase", {})
    if not isinstance(pd5_phase, dict):
        pd5_phase = {}
    pd5_phase_name = str(pd5_phase.get("phase", "exploring"))
    pd5_phase_score = _to_float(pd5_phase.get("phase_score", 0.0), 0.0)
    pd5_phase_mult = _to_float(pd5_phase.get("lr_multiplier", pd5_auto_lr.get("phase_lr_multiplier", 1.0)), 1.0)
    pd5_phase_transition = bool(pd5_phase.get("transition_applied", False))
    pd6_eq = parallel_decision_eq_v06.get("equilibrium", {})
    if not isinstance(pd6_eq, dict):
        pd6_eq = {}
    pd6_alpha = pd6_eq.get("alpha", {})
    if not isinstance(pd6_alpha, dict):
        pd6_alpha = {}
    pd6_beta = pd6_eq.get("beta", {})
    if not isinstance(pd6_beta, dict):
        pd6_beta = {}
    pd6_gamma = pd6_eq.get("gamma", {})
    if not isinstance(pd6_gamma, dict):
        pd6_gamma = {}
    pd6_score = _to_float(pd6_eq.get("equilibrium_score", 0.0), 0.0)
    pd6_phase = str(pd6_eq.get("phase", "exploring"))

    out = output_html or DEFAULT_OUTPUT_HTML
    out.parent.mkdir(parents=True, exist_ok=True)

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Scheduler OS Dashboard</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px;background:#f7f9fc;color:#1f2430}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}}
.card{{background:#fff;border:1px solid #dbe3ef;border-radius:10px;padding:10px;min-width:180px}}
.v{{font-size:20px;font-weight:700}}
table{{border-collapse:collapse;width:100%;background:#fff;margin-bottom:12px}}
th,td{{border:1px solid #e1e7f0;padding:7px;font-size:12px;text-align:left}}
th{{background:#f1f5fb}}
.ok{{color:#1b5e20;font-weight:700}}
.ng{{color:#b71c1c;font-weight:700}}
.warn{{color:#8a6d1d;font-weight:700}}
.info{{color:#0d47a1;font-weight:700}}
.sec{{margin-top:14px}}
.heatmap-table td{{text-align:center;font-size:11px;font-weight:700;color:#1f2430}}
.heat-safe{{background-color:#66c2a5}}
.heat-stable{{background-color:#fc8d62}}
.heat-fast{{background-color:#8da0cb}}
.heat-unknown{{background-color:#d6dde8}}
.zd-auto{{background-color:#ef5350;color:#fff;text-align:center;font-size:11px;font-weight:700}}
.zd-safe{{background-color:#64b5f6;color:#1f2430;text-align:center;font-size:11px;font-weight:700}}
.zd-stable{{background-color:#81c784;color:#1f2430;text-align:center;font-size:11px;font-weight:700}}
.zd-fast{{background-color:#ffd54f;color:#1f2430;text-align:center;font-size:11px;font-weight:700}}
.zd-defrost{{background-color:#ff9800;color:#1f2430;text-align:center;font-size:11px;font-weight:700}}
.rate-breakdown-table td{{text-align:right}}
.sign-pos{{background-color:rgba(94,191,104,0.18)}}
.sign-neg{{background-color:rgba(227,93,93,0.18)}}
.sign-neutral{{background-color:rgba(150,150,150,0.10)}}
.sync-heatmap-7d{{display:flex;gap:4px;align-items:center;flex-wrap:wrap}}
.sync-heat-cell{{width:18px;height:18px;border-radius:3px;border:1px solid #d9e2ef}}
.sync-heat-pushed{{background:#4CAF50}}
.sync-heat-nochanges{{background:#FFC107}}
.sync-heat-skipped{{background:#FF5722}}
.sync-heat-unknown{{background:#9E9E9E}}
.civilization-heatmap-7d{{display:flex;gap:4px;align-items:center;flex-wrap:wrap}}
.civ-heat-cell{{width:20px;height:20px;border-radius:4px;border:1px solid #d9e2ef}}
.civilization-calendar{{display:grid;grid-template-columns:repeat(7, 18px);gap:4px;margin-top:8px}}
.civ-cal-cell{{width:18px;height:18px;border-radius:3px;border:1px solid #d9e2ef}}
.civ-heat-stable-pushed{{background:#2E7D32}}
.civ-heat-stable-nochanges{{background:#9CCC65}}
.civ-heat-stable-skipped{{background:#FF7043}}
.civ-heat-converging-pushed{{background:#43A047}}
.civ-heat-converging-nochanges{{background:#C0CA33}}
.civ-heat-converging-skipped{{background:#FF8A65}}
.civ-heat-exploring-pushed{{background:#26A69A}}
.civ-heat-exploring-nochanges{{background:#80DEEA}}
.civ-heat-exploring-skipped{{background:#EF5350}}
.civ-heat-unknown{{background:#9E9E9E}}
.conv-badge{{display:inline-block;padding:3px 8px;border-radius:999px;font-size:11px;font-weight:700}}
.conv-ok{{background:#e7f6ea;color:#1b5e20;border:1px solid #b8e0bf}}
.conv-ng{{background:#fdecea;color:#b71c1c;border:1px solid #f1b8b8}}
</style></head><body>
<h2>Scheduler OS (v1.2)</h2>
<div class="kpi">
  <div class="card"><div>total tasks</div><div class="v">{_to_int(summary.get('total', 0))}</div></div>
  <div class="card"><div>success</div><div class="v">{_to_int(summary.get('success', 0))}</div></div>
  <div class="card"><div>failed</div><div class="v">{_to_int(summary.get('failed', 0))}</div></div>
  <div class="card"><div>retried</div><div class="v">{_to_int(heal_summary.get('retried', 0))}</div></div>
  <div class="card"><div>retry_success</div><div class="v">{_to_int(heal_summary.get('retry_success', 0))}</div></div>
  <div class="card"><div>retry_failed</div><div class="v">{_to_int(heal_summary.get('retry_failed', 0))}</div></div>
  <div class="card"><div>auto_apply_count</div><div class="v">{_to_int(apply_summary.get('applied_count', 0))}</div></div>
  <div class="card"><div>evolution_profile</div><div class="v {profile_class}">{evo_profile}</div></div>
  <div class="card"><div>latest_snapshot_id</div><div style="font-size:12px">{snapshot_sync_meta.get('latest_snapshot_id', '-')}</div></div>
  <div class="card"><div>latest_commit_hash</div><div class="v">{snapshot_sync_meta.get('latest_commit_hash', '-')}</div></div>
  <div class="card"><div>latest_commit_message</div><div style="font-size:12px">{snapshot_sync_meta.get('latest_commit_message', '(none)')}</div></div>
  <div class="card"><div>generation_count</div><div class="v">{_to_int(snapshot_sync_meta.get('generation_count', 0), 0)}</div></div>
  <div class="card"><div>github_sync_status</div><div class="v">{str(snapshot_sync_meta.get('latest_sync_status', 'unknown'))}</div></div>
  <div class="card"><div>Profile Changes (Recent 3)</div>{profile_changes_kpi}</div>
  <div class="card">
    <div>mini_health</div>
    <div class="v {mini_health_class}">{'green' if mini_health_class == 'ok' else ('yellow' if mini_health_class == 'warn' else 'red')}</div>
    <div style="font-size:12px">errors={len(mini_health_errors) if isinstance(mini_health_errors, list) else 0}, warnings={len(mini_health_warnings) if isinstance(mini_health_warnings, list) else 0}</div>
    <div style="font-size:12px">avg_policy={_to_float(mini_health_stats.get('avg_policy_score_recent', 0.0), 0.0):.3f}, entries={_to_int(mini_health_stats.get('recent_rows', 0))}</div>
  </div>
</div>

<div class="sec"><h3>GitHub Sync Trend (7 days)</h3>
<canvas id="githubSyncTrendChart" width="980" height="110" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<div class="sync-heatmap-7d" style="margin-top:8px">{_build_github_sync_heatmap_cells(github_sync_trend)}</div>
</div>

<div class="sec"><h3>Civilization State Heatmap (Sync × Phase, 7 days)</h3>
<div class="civilization-heatmap-7d">{_build_civilization_heatmap_cells(github_sync_history, snapshot_store_dir or DEFAULT_SNAPSHOT_STORE_DIR, 7)}</div>
</div>

<div class="sec"><h3>Civilization Calendar (last {cal_days} days)</h3>
<div class="civilization-calendar">{_build_civilization_calendar_cells(github_sync_history, snapshot_store_dir or DEFAULT_SNAPSHOT_STORE_DIR, cal_days)}</div>
</div>

<div class="sec"><h3>Parallel Decision KPI (v0.2)</h3>
<div class="kpi">
  <div class="card"><div>selected proposal</div><div class="v">{str(pd_selected.get('id', '-'))}</div></div>
  <div class="card"><div>selected score</div><div class="v">{_to_float(pd_selected.get('score', 0.0), 0.0):.6f}</div></div>
  <div class="card"><div>avg_stability</div><div class="v">{_to_float(pd_quality_summary.get('avg_stability', 0.0), 0.0):.6f}</div></div>
  <div class="card"><div>avg_drift</div><div class="v">{_to_float(pd_quality_summary.get('avg_drift', 0.0), 0.0):.6f}</div></div>
  <div class="card"><div>avg_risk</div><div class="v">{_to_float(pd_quality_summary.get('avg_risk', 0.0), 0.0):.6f}</div></div>
  <div class="card"><div>parallel_decision_version</div><div>{str(pd_meta.get('version', '-'))}</div></div>
</div>
<table>
  <thead><tr><th>proposal</th><th>score</th><th>base_score</th><th>quality_adjustment</th></tr></thead>
  <tbody>{_build_parallel_ranked_rows(pd_ranked)}</tbody>
</table>
</div>

<div class="sec"><h3>Parallel Decision Correlation Panel (v0.4)</h3>
<div class="kpi">
  <div class="card"><div>selected proposal</div><div class="v">{str(pd3_selected.get('id', '-'))}</div></div>
  <div class="card"><div>selected score</div><div class="v">{_to_float(pd3_selected.get('score', 0.0), 0.0):.6f}</div></div>
  <div class="card"><div>alpha(before → after)</div><div class="v">{pd3_alpha_before:.4f} → {pd3_alpha_after:.4f}</div></div>
  <div class="card"><div>beta(before → after)</div><div class="v">{pd3_beta_before:.4f} → {pd3_beta_after:.4f}</div></div>
  <div class="card"><div>gamma(before → after)</div><div class="v">{pd3_gamma_before:.4f} → {pd3_gamma_after:.4f}</div></div>
  <div class="card"><div>parallel_decision_version</div><div>{str(pd3_meta.get('version', '-'))}</div></div>
</div>
<table>
  <thead><tr><th>delta_alpha</th><th>delta_beta</th><th>delta_gamma</th><th>avg_stability</th><th>avg_drift</th><th>avg_risk</th></tr></thead>
  <tbody>
    <tr>
      <td>{pd3_delta_alpha:+.6f}</td>
      <td>{pd3_delta_beta:+.6f}</td>
      <td>{pd3_delta_gamma:+.6f}</td>
      <td>{_to_float(pd3_quality_summary.get('avg_stability', 0.0), 0.0):.6f}</td>
      <td>{_to_float(pd3_quality_summary.get('avg_drift', 0.0), 0.0):.6f}</td>
      <td>{_to_float(pd3_quality_summary.get('avg_risk', 0.0), 0.0):.6f}</td>
    </tr>
  </tbody>
</table>
<table>
  <thead><tr><th>proposal</th><th>score</th><th>base_score</th><th>quality_adjustment</th></tr></thead>
  <tbody>{_build_parallel_ranked_rows(pd3_ranked)}</tbody>
</table>
<div class="kpi">
  <div class="card"><div>Corr(alpha, stability)</div><div class="v">{_to_float(pd3_corr_kpis.get('corr_alpha_stability', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>Corr(beta, drift)</div><div class="v">{_to_float(pd3_corr_kpis.get('corr_beta_drift', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>Corr(gamma, risk)</div><div class="v">{_to_float(pd3_corr_kpis.get('corr_gamma_risk', 0.0), 0.0):+.3f}</div></div>
</div>
<div class="kpi">
  <div class="card"><div>used_lr_alpha</div><div class="v">{_to_float(pd5_used_lr.get('alpha', 0.0), 0.0):.4f}</div></div>
  <div class="card"><div>used_lr_beta</div><div class="v">{_to_float(pd5_used_lr.get('beta', 0.0), 0.0):.4f}</div></div>
  <div class="card"><div>used_lr_gamma</div><div class="v">{_to_float(pd5_used_lr.get('gamma', 0.0), 0.0):.4f}</div></div>
  <div class="card"><div>prev_lr(alpha,beta,gamma)</div><div style="font-size:12px">{_to_float(pd5_prev_lr.get('alpha', 0.0), 0.0):.4f}, {_to_float(pd5_prev_lr.get('beta', 0.0), 0.0):.4f}, {_to_float(pd5_prev_lr.get('gamma', 0.0), 0.0):.4f}</div></div>
  <div class="card"><div>raw_lr(alpha,beta,gamma)</div><div style="font-size:12px">{_to_float(pd5_raw_lr.get('alpha', 0.0), 0.0):.4f}, {_to_float(pd5_raw_lr.get('beta', 0.0), 0.0):.4f}, {_to_float(pd5_raw_lr.get('gamma', 0.0), 0.0):.4f}</div></div>
  <div class="card"><div>auto_lr_corr(alpha,beta,gamma)</div><div style="font-size:12px">{pd5_corr_alpha:+.3f}, {pd5_corr_beta:+.3f}, {pd5_corr_gamma:+.3f}</div></div>
  <div class="card"><div>Decision Phase</div><div class="v {'ok' if pd5_phase_name == 'stable' else ('warn' if pd5_phase_name == 'converging' else 'ng')}">{pd5_phase_name}</div></div>
  <div class="card"><div>Phase Score</div><div class="v">{pd5_phase_score:.3f}</div></div>
  <div class="card"><div>Phase LR Multiplier</div><div class="v">{pd5_phase_mult:.3f}</div></div>
  <div class="card"><div>Phase Transition</div><div class="v {'warn' if pd5_phase_transition else 'ok'}">{str(pd5_phase_transition).lower()}</div></div>
</div>
<div class="kpi">
  <div class="card"><div>equilibrium_score</div><div class="v">{pd6_score:.3f}</div></div>
  <div class="card"><div>phase</div><div class="v {'ok' if pd6_phase == 'stable' else ('warn' if pd6_phase == 'converging' else 'ng')}">{pd6_phase}</div></div>
</div>
<table>
  <thead><tr><th>axis</th><th>delta_lr</th><th>var_lr</th><th>delta_weight</th><th>score</th></tr></thead>
  <tbody>
    <tr><td>alpha</td><td>{_to_float(pd6_alpha.get('delta_lr', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_alpha.get('var_lr', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_alpha.get('delta_weight', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_alpha.get('score', 0.0), 0.0):.3f}</td></tr>
    <tr><td>beta</td><td>{_to_float(pd6_beta.get('delta_lr', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_beta.get('var_lr', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_beta.get('delta_weight', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_beta.get('score', 0.0), 0.0):.3f}</td></tr>
    <tr><td>gamma</td><td>{_to_float(pd6_gamma.get('delta_lr', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_gamma.get('var_lr', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_gamma.get('delta_weight', 0.0), 0.0):.6f}</td><td>{_to_float(pd6_gamma.get('score', 0.0), 0.0):.3f}</td></tr>
  </tbody>
</table>
<canvas id="parallelDecisionWeightTrendChart" width="980" height="170" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<canvas id="parallelDecisionLrTrendChart" width="980" height="120" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;margin-top:8px;"></canvas>
</div>

<div class="sec"><h3>Task Health</h3>
<table>
  <thead><tr><th>task</th><th>last_result</th><th>last_run_time</th><th>next_run_time</th><th>status</th></tr></thead>
  <tbody>{_build_status_rows(tasks)}</tbody>
</table></div>

<div class="sec"><h3>Self-Heal Result (1 retry/task/day)</h3>
<table>
  <thead><tr><th>task</th><th>initial</th><th>retry</th><th>timestamp</th></tr></thead>
  <tbody>{_build_heal_rows(attempts)}</tbody>
</table></div>

<div class="sec"><h3>Dynamic Plan (proposal only)</h3>
<div class="card" style="margin-bottom:10px">
  <div>inputs: match_rate={plan_inputs.get('zero_api_match_rate', 0)}, drift_var={plan_inputs.get('drift_variance', 0)}, role_ratio_diff={plan_inputs.get('role_ratio_diff', 0)}, revision_recent={plan_inputs.get('revision_recent', 0)}, failures={plan_inputs.get('failure_count_recent', 0)}</div>
</div>
<table>
  <thead><tr><th>task</th><th>current</th><th>recommended</th><th>shift(min)</th><th>reason</th></tr></thead>
  <tbody>{_build_plan_rows(changes)}</tbody>
</table>
</div>

<div class="sec"><h3>Decision Trace</h3>
<div class="kpi">
  <div class="card"><div>weighted_score</div><div class="v">{trace_weighted_score:.6f}</div></div>
  <div class="card"><div>final_shift_minutes</div><div class="v">{trace_final_shift}</div></div>
  <div class="card"><div>sensor_stability_score</div><div class="v">{_to_float(decision_trace.get('sensor_stability_score', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>reason</div><div>{trace_reason or "-"}</div></div>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th colspan="2">weights</th></tr></thead>
      <tbody>{_build_kv_rows(trace_weights, "{v}")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th colspan="2">components</th></tr></thead>
      <tbody>{_build_kv_rows(trace_components, "{v}")}</tbody>
    </table>
  </div>
</div>
</div>

<div class="sec"><h3>Weight Update (v1.6 Self-Tuning)</h3>
<div class="kpi">
  <div class="card"><div>applied</div><div class="v">{str(trace_weight_update.get('applied', False)).lower()}</div></div>
  <div class="card"><div>reason</div><div>{trace_weight_update.get('reason', '-') or '-'}</div></div>
  <div class="card"><div>alpha_old</div><div class="v">{_to_float(trace_weight_update.get('alpha_old', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>alpha_new</div><div class="v">{_to_float(trace_weight_update.get('alpha_new', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>alpha_reason</div><div>{trace_weight_update.get('alpha_reason', '-') or '-'}</div></div>
  <div class="card"><div>max_delta</div><div class="v">{_to_float(trace_weight_update.get('max_delta', 0.0), 0.0):.3f}</div></div>
</div>
</div>

<div class="sec"><h3>v1.5 Guarded Auto-Apply</h3>
<div class="card" style="margin-bottom:10px">
  <div>decision={apply_result.get('decision','')} mode={apply_result.get('mode','')}</div>
  <div>avg_confidence={guard.get('avg_confidence', 0)} recent_failures={guard.get('recent_failures', 0)}</div>
</div>
</div>

<div class="sec"><h3>7–14 day History</h3>
<div class="card" style="margin-bottom:10px"><div>{history_insight}</div></div>
<table>
  <thead><tr><th>date</th><th>failure_count</th><th>heal_count</th><th>heal_success</th><th>avg_plan_shift(min)</th><th>auto_apply_count</th><th>weighted_score</th><th>final_shift</th><th>reason</th></tr></thead>
  <tbody>{_build_history_rows(history)}</tbody>
</table>
</div>

<div class="sec"><h3>Decision Trace Timeline (7–14 days)</h3>
<canvas id="decisionTraceChart" width="980" height="220" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>weighted_score</th><th>final_shift_minutes</th><th>reason</th></tr></thead>
  <tbody>{_build_trace_timeline_rows(history)}</tbody>
</table>
</div>

<div class="sec"><h3>Output Convergence Trace (v0.1)</h3>
<div class="kpi">
  <div class="card"><div>iterations</div><div class="v">{_to_int(convergence_trace.get('iterations_count', 0), 0)}</div></div>
  <div class="card"><div>converged</div><div class="v"><span class="conv-badge {'conv-ok' if bool(convergence_trace.get('converged', False)) else 'conv-ng'}">{'converged' if bool(convergence_trace.get('converged', False)) else 'not_converged'}</span></div></div>
  <div class="card"><div>anomaly_status(v0.3)</div><div class="v {conv_anomaly_class}">{conv_anomaly_status}</div><div style="font-size:12px">reasons={conv_anomaly_reasons_text}</div></div>
  <div class="card"><div>drift_forecast(v0.4)</div><div class="v {conv_drift_class}">{conv_drift_level}</div><div style="font-size:12px">likelihood={conv_drift_likelihood:.3f} / drivers={conv_drift_drivers_text}</div></div>
  <div class="card"><div>self_heal(v0.6)</div><div class="v {conv_sh_class}">{conv_sh_action}</div><div style="font-size:12px">triggered={str(conv_sh_triggered).lower()} / severity={conv_sh_severity} / reasons={conv_sh_reasons_text}</div><div style="font-size:12px">applied: rerun={str(conv_sh_applied_rerun).lower()} / reset={str(conv_sh_applied_reset).lower()} / depth_boost={conv_sh_applied_boost} / max_retries={conv_sh_applied_max_retry}</div></div>
  <div class="card"><div>self_heal_outcome(v0.6.2)</div><div class="v {conv_sh_outcome_class}">{conv_sh_outcome}</div><div style="font-size:12px">delta_like={conv_sh_outcome_like_delta:+.3f} / level_delta={conv_sh_outcome_level_delta:+d} / anomaly_delta={conv_sh_outcome_anomaly_delta:+d}</div></div>
  <div class="card"><div>self_heal_policy(v0.7)</div><div class="v">overall_success={conv_sh_policy_overall_success:.3f}</div><div style="font-size:12px">samples={conv_sh_policy_sample_count} / over_treatment={conv_sh_policy_over_treatment} / guard_depth={conv_sh_policy_guard_depth}</div><div style="font-size:12px">depth_bias={conv_sh_policy_depth_bias:.3f} / reset_pref={conv_sh_policy_reset_pref:.3f} / rerun_prio={conv_sh_policy_rerun_prio:.3f}</div><div style="font-size:12px">top_driver={conv_sh_policy_top_driver} / pattern={conv_sh_policy_pattern}</div></div>
  <div class="card"><div>civilization_insight(v2.1)</div><div class="v {conv_civ_class}">{conv_civ_status}</div><div style="font-size:12px">generation={conv_civ_generation} / population={conv_civ_population} / diversity={conv_civ_diversity:.3f}</div><div style="font-size:12px">dominance_gap={conv_civ_dominance:.3f} / newborn_ratio={conv_civ_newborn:.3f}</div><div style="font-size:12px">flags={conv_civ_flags_text}</div><div style="font-size:12px">recommendation={conv_civ_recommendation}</div></div>
  <div class="card"><div>civilization_insight_trend(v2.1.2)</div><div class="v {conv_civ_trend_class}">latest_stability={conv_civ_trend_latest_stability:.3f}</div><div style="font-size:12px">avg_7d={conv_civ_trend_avg_stability:.3f} / slope_7d={conv_civ_trend_slope_stability:+.4f} / collapse_risk={conv_civ_trend_collapse_risk:.3f}</div><div style="font-size:12px">mode={conv_civ_trend_mode} / depth_limit={conv_civ_trend_depth_limit} / reset_boost={conv_civ_trend_reset_boost:.3f} / branch_bias={conv_civ_trend_branch_bias}</div><div style="font-size:12px">samples={conv_civ_trend_sample_count} / flags={conv_civ_trend_flags_text}</div></div>
  <div class="card"><div>parallel_civilization_compare(v2.2)</div><div class="v {conv_multi_class}">winner={conv_multi_winner_profile}</div><div style="font-size:12px">composite={conv_multi_winner_composite:.3f} / selected={conv_multi_winner_selected:.3f} / profiles={conv_multi_sample_count}</div><div style="font-size:12px">winner_margin={conv_multi_margin:+.3f} / decision_confidence={conv_multi_confidence}</div><div style="font-size:12px">{conv_multi_reason}</div><div style="font-size:12px">{conv_multi_reason_detail}</div></div>
  <div class="card"><div>civilization_gene(v2.3)</div><div class="v {conv_gene_class}">winner={conv_gene_winner_profile}</div><div style="font-size:12px">dominant_gene={conv_gene_dom_name} ({conv_gene_dom_value:+.3f}) / stability_index={conv_gene_stability_idx:.3f}</div><div style="font-size:12px">traits={conv_gene_traits_text}</div><div style="font-size:12px">{conv_gene_explanation}</div></div>
  <div class="card"><div>stability_score</div><div class="v">{_to_float(convergence_stability_kpi.get('stability_score', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>steps_score</div><div class="v">{_to_float(convergence_stability_kpi.get('steps_score', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>final_quality</div><div class="v">{_to_float(convergence_stability_kpi.get('final_quality_score', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>monotonicity</div><div class="v">{_to_float(convergence_stability_kpi.get('monotonicity_score', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>variance_score</div><div class="v">{_to_float(convergence_stability_kpi.get('variance_score', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>contradiction_score</div><div class="v">{_to_float(convergence_stability_kpi.get('contradiction_score', 0.0), 0.0):.3f}</div></div>
</div>
<div class="card" style="margin-bottom:8px">
  <div>instant_drop={str(conv_anomaly_instant_drop).lower()} / downward_trend={str(conv_anomaly_downward_trend).lower()} / component_anomaly={json.dumps(conv_anomaly_component, ensure_ascii=False)}</div>
</div>
<canvas id="convergenceTraceChart" width="980" height="180" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>iter</th><th>drift</th><th>coherence</th><th>contradiction</th><th>delta_drift</th><th>converged</th><th>output_excerpt</th></tr></thead>
  <tbody>{_build_convergence_trace_rows(convergence_trace.get('iterations', []) if isinstance(convergence_trace.get('iterations'), list) else [])}</tbody>
</table>
<div class="card"><div>final_output_excerpt</div><pre style="white-space:pre-wrap;margin:6px 0 0 0">{str(convergence_trace.get('final_output_excerpt', '') or '-')}</pre></div>
</div>
<div class="sec"><h4>Parallel Civilization Comparison (v2.2)</h4>
<table>
  <thead><tr><th>rank</th><th>profile</th><th>composite</th><th>selected</th><th>status</th><th>flags</th><th>gene</th></tr></thead>
  <tbody>{_build_parallel_multi_compare_rows(conv_multi_profiles, gene_thresholds)}</tbody>
</table>
</div>
<div class="sec"><h4>Convergence Stability Trend (7 days)</h4>
<div class="kpi">
  <div class="card"><div>latest_stability</div><div class="v">{conv_latest_stability:.3f}</div></div>
  <div class="card"><div>avg_stability_7d</div><div class="v">{conv_avg_stability:.3f}</div></div>
  <div class="card"><div>latest_final_quality</div><div class="v">{conv_latest_final_quality:.3f}</div></div>
</div>
<canvas id="convergenceStabilityTrendChart" width="980" height="150" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
</div>
<div class="sec"><h4>Drift Likelihood Trend (7 days)</h4>
<div class="kpi">
  <div class="card"><div>latest_likelihood</div><div class="v">{conv_drift_latest:.3f}</div></div>
  <div class="card"><div>avg_likelihood_7d</div><div class="v">{conv_drift_avg_7d:.3f}</div></div>
  <div class="card"><div>slope_7d</div><div class="v">{conv_drift_slope_7d:+.4f}</div></div>
  <div class="card"><div>drift_velocity_alert</div><div class="v {conv_drift_velocity_class}">{conv_drift_velocity_text}</div></div>
</div>
<canvas id="convergenceDriftTrendChart" width="980" height="150" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
</div>
<div class="sec"><h4>Civilization Insight Trend (7 days)</h4>
<canvas id="civilizationInsightTrendChart" width="980" height="150" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
</div>
<div class="sec"><h4>Parallel Semantic Integration Trend (v0.5)</h4>
<div class="kpi">
  <div class="card"><div>latest_merges</div><div class="v">{pin_latest_merges}</div></div>
  <div class="card"><div>avg_merges_7d</div><div class="v">{pin_avg_merges:.2f}</div></div>
  <div class="card"><div>latest_pre_groups</div><div class="v">{pin_latest_pre}</div></div>
  <div class="card"><div>latest_post_groups</div><div class="v">{pin_latest_post}</div></div>
  <div class="card"><div>latest_compression_delta</div><div class="v">{pin_latest_delta}</div></div>
  <div class="card"><div>latest_centroid_mean</div><div class="v">{pin_latest_mean:.4f}</div></div>
  <div class="card"><div>latest_centroid_std</div><div class="v">{pin_latest_std:.4f}</div></div>
</div>
<canvas id="parallelIntegrationTrendChart" width="980" height="150" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
</div>
<div class="sec"><h4>Observation Alerts (Gen1 v1.0)</h4>
<div class="kpi">
  <div class="card"><div>alert_triggered</div><div class="v {gen1_alert_class}">{str(gen1_alert_triggered).lower()}</div></div>
  <div class="card"><div>window_days</div><div class="v">{gen1_window_days}</div></div>
  <div class="card"><div>merge_spike</div><div class="v">{str(gen1_merge_spike).lower()}</div></div>
  <div class="card"><div>std_spike</div><div class="v">{str(gen1_std_spike).lower()}</div></div>
  <div class="card"><div>missing_history</div><div class="v">{str(gen1_missing_history).lower()}</div></div>
  <div class="card"><div>missing_count</div><div class="v">{gen1_missing_count}</div></div>
  <div class="card"><div>merge_delta_ratio</div><div class="v">{gen1_merge_delta_ratio:+.3f}</div></div>
  <div class="card"><div>std_zscore</div><div class="v">{gen1_std_zscore:+.3f}</div></div>
  <div class="card"><div>false_positive_rate</div><div class="v {gen1_precision_class}">{gen1_precision_rate:.3f}</div></div>
  <div class="card"><div>evaluated_alerts</div><div class="v">{gen1_precision_eval}</div></div>
  <div class="card"><div>alert_history_rows</div><div class="v">{gen1_alert_history_count}</div></div>
</div>
</div>
<div class="sec"><h4>Auto Threshold Tuning (Gen2 v2.01)</h4>
<div class="kpi">
  <div class="card"><div>tuning_skipped</div><div class="v {gen2_status_class}">{str(gen2_skip).lower()}</div></div>
  <div class="card"><div>tuned</div><div class="v">{str(gen2_tuned).lower()}</div></div>
  <div class="card"><div>merge_spike_threshold</div><div class="v">{gen2_merge_threshold:.4f}</div></div>
  <div class="card"><div>std_spike_threshold</div><div class="v">{gen2_std_threshold:.4f}</div></div>
  <div class="card"><div>history_missing_count</div><div class="v">{gen2_missing_count}</div></div>
  <div class="card"><div>reason</div><div class="v" style="font-size:12px">{gen2_reason}</div></div>
  <div class="card"><div>last_tuned_at</div><div class="v" style="font-size:12px">{gen2_last_ts}</div></div>
</div>
</div>

<div class="sec"><h3>Reasoning Mode Heatmap (14 days)</h3>
<table class="heatmap-table">
  <thead><tr>{''.join(f"<th>{d}</th>" for d in reasoning_mode_heatmap.get('days', []))}</tr></thead>
  <tbody>{_build_reasoning_mode_heatmap_cells(reasoning_mode_heatmap)}</tbody>
</table>
<div class="kpi">
  <div class="card"><div>safe ratio</div><div class="v">{_to_float((reasoning_mode_heatmap.get('ratio', {}) or {}).get('safe', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>stable ratio</div><div class="v">{_to_float((reasoning_mode_heatmap.get('ratio', {}) or {}).get('stable', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>fast ratio</div><div class="v">{_to_float((reasoning_mode_heatmap.get('ratio', {}) or {}).get('fast', 0.0), 0.0):.3f}</div></div>
</div>
</div>

<div class="sec"><h3>Reasoning Mode Transition Matrix (30 days)</h3>
<table>
  <thead><tr><th>from \\ to</th><th>safe</th><th>stable</th><th>fast</th></tr></thead>
  <tbody>{_build_reasoning_mode_transition_rows(reasoning_mode_transition_matrix)}</tbody>
</table>
</div>

<div class="sec"><h3>Zero Drift Auto Mode (30 days)</h3>
<div class="kpi">
  <div class="card"><div>zero_drift_auto_count_30d</div><div class="v">{_to_int(zero_drift_kpis.get('zero_drift_auto_count_30d', 0), 0)}</div></div>
  <div class="card"><div>safe_to_safe_ratio_30d</div><div class="v">{_to_float(zero_drift_kpis.get('safe_to_safe_ratio_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>reasoning_stability_avg_7d</div><div class="v">{_to_float(zero_drift_kpis.get('reasoning_stability_avg_7d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>last_zero_drift_reason</div><div style="font-size:12px">{zero_drift_kpis.get('last_zero_drift_reason', '') or '-'}</div></div>
  <div class="card"><div>defrost_events_count_30d</div><div class="v">{_to_int(zero_drift_kpis.get('defrost_events_count_30d', 0), 0)}</div></div>
  <div class="card"><div>last_defrost_reason</div><div style="font-size:12px">{zero_drift_kpis.get('last_defrost_reason', '') or '-'}</div></div>
</div>
<table class="heatmap-table">
  <thead><tr>{''.join(f"<th>{str(h.get('date',''))}</th>" for h in [x for x in history[-30:] if isinstance(x, dict)])}</tr></thead>
  <tbody>{_build_zero_drift_timeline_cells(history)}</tbody>
</table>
<table>
  <thead><tr><th>date</th><th>triggered</th><th>safe_to_safe_ratio</th><th>reasoning_stability</th><th>reasoning_stability_avg_7d</th><th>risk_flags_trigger</th><th>zero_drift_reason</th></tr></thead>
  <tbody>{_build_zero_drift_trigger_rows(history)}</tbody>
</table>
</div>

<div class="sec"><h3>Zero Inference Stability v1.0</h3>
<div class="cards">
  <div class="card"><div>latest_zero_drift</div><div class="v">{_to_float(zero_inference_kpis.get('latest_zero_drift', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>latest_zero_coherence</div><div class="v">{_to_float(zero_inference_kpis.get('latest_zero_coherence', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>latest_zero_stability</div><div class="v">{_to_float(zero_inference_kpis.get('latest_zero_stability', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>latest_refine_iterations</div><div class="v">{_to_int(zero_inference_kpis.get('latest_refine_iterations', 0), 0)}</div></div>
  <div class="card"><div>latest_drift_initial</div><div class="v">{_to_float(zero_inference_kpis.get('latest_drift_initial', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>latest_drift_final</div><div class="v">{_to_float(zero_inference_kpis.get('latest_drift_final', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>latest_drift_delta</div><div class="v">{_to_float(zero_inference_kpis.get('latest_drift_delta', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>latest_drift_ratio</div><div class="v">{_to_float(zero_inference_kpis.get('latest_drift_ratio', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_zero_drift_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_zero_drift_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_zero_stability_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_zero_stability_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_refine_iterations_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_refine_iterations_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_drift_initial_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_drift_initial_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_drift_final_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_drift_final_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_drift_delta_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_drift_delta_30d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_drift_ratio_30d</div><div class="v">{_to_float(zero_inference_kpis.get('avg_drift_ratio_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>adoption_rate_30d</div><div class="v">{_to_float(zero_inference_kpis.get('adoption_rate_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>drift_today_vs_yesterday</div><div class="v">{_to_float(zero_inference_compare.get('drift_delta_day', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>drift_today_vs_avg30d</div><div class="v">{_to_float(zero_inference_compare.get('drift_delta_avg', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>stability_today_vs_yesterday</div><div class="v">{_to_float(zero_inference_compare.get('stability_delta_day', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>drift_initial_today_vs_yesterday</div><div class="v">{_to_float(zero_inference_compare.get('drift_initial_delta_day', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>drift_delta_today_vs_yesterday</div><div class="v">{_to_float(zero_inference_compare.get('drift_delta_delta_day', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>refine_iterations_today_vs_yesterday</div><div class="v">{_to_float(zero_inference_compare.get('refine_iterations_delta_day', 0.0), 0.0):+.1f}</div></div>
</div>
<table>
  <thead><tr><th>date</th><th>zero_drift</th><th>zero_coherence</th><th>zero_stability</th><th>refine_iterations</th><th>drift_initial</th><th>drift_final</th><th>drift_delta</th><th>drift_ratio</th><th>zero_heal_priority</th><th>reasoning_mode</th></tr></thead>
  <tbody>{_build_zero_inference_rows(history)}</tbody>
</table>
</div>

<div class="sec"><h3>Zero Drift × Rule Update Rate Correlation (30 days)</h3>
<div class="kpi">
  <div class="card"><div>zd_auto_count_30d</div><div class="v">{_to_int(zero_drift_rate_correlation.get('zero_drift_auto_count_30d', 0), 0)}</div></div>
  <div class="card"><div>avg_rule_update_rate_30d</div><div class="v">{_to_float(zero_drift_rate_correlation.get('avg_rule_update_rate_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>avg_stability_30d</div><div class="v">{_to_float(zero_drift_rate_correlation.get('avg_stability_30d', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>last_zero_drift_state</div><div class="v">{str(zero_drift_rate_correlation.get('last_zero_drift_state', 'normal'))}</div></div>
  <div class="card"><div>state_count_normal</div><div class="v">{_to_int(((zero_drift_rate_correlation.get('state_counts', {}) or {}).get('normal', 0)), 0)}</div></div>
  <div class="card"><div>state_count_auto</div><div class="v">{_to_int(((zero_drift_rate_correlation.get('state_counts', {}) or {}).get('auto', 0)), 0)}</div></div>
  <div class="card"><div>state_count_defrost</div><div class="v">{_to_int(((zero_drift_rate_correlation.get('state_counts', {}) or {}).get('defrost', 0)), 0)}</div></div>
</div>
<div class="card" style="margin-bottom:10px;font-size:12px">
  <span style="display:inline-block;width:10px;height:10px;background:rgba(150,150,150,0.18);margin-right:6px;border-radius:2px"></span>normal
  <span style="display:inline-block;width:10px;height:10px;background:rgba(80,150,255,0.24);margin:0 6px 0 14px;border-radius:2px"></span>auto
  <span style="display:inline-block;width:10px;height:10px;background:rgba(255,150,80,0.24);margin:0 6px 0 14px;border-radius:2px"></span>defrost
</div>
<canvas id="zeroDriftRateCorrelationChart" width="980" height="180" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>rule_update_rate</th><th>reasoning_stability_latest</th><th>zero_drift_state</th></tr></thead>
  <tbody>{_build_zero_drift_rate_correlation_rows(zero_drift_rate_correlation)}</tbody>
</table>
<h4>Rule Update Rate Breakdown (30 days)</h4>
<table class="rate-breakdown-table">
  <thead><tr><th>Date</th><th>Base</th><th>Stability</th><th>Drift</th><th>Spike</th><th>Final</th></tr></thead>
  <tbody>{_build_rate_reason_rows(rate_reason_data)}</tbody>
</table>
</div>

<div class="sec"><h3>Causal Influence Panel (ZD × Stability × Rate)</h3>
<div class="kpi">
  <div class="card"><div>corr(zero_drift_state, rate)</div><div class="v">{_to_float(causal_influence.get('corr_zd_rate', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>corr(stability, rate)</div><div class="v">{_to_float(causal_influence.get('corr_stability_rate', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>corr(risk_flags, rate)</div><div class="v">{_to_float(causal_influence.get('corr_risk_rate', 0.0), 0.0):.3f}</div></div>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
  <div>
    <h4 style="margin:6px 0">ZD-state × Stability</h4>
    <table>
      <thead><tr><th>from \\ to</th><th>low</th><th>mid</th><th>high</th></tr></thead>
      <tbody>{_build_causal_matrix_rows_zd((causal_influence.get('matrix_zd_stability') or {}))}</tbody>
    </table>
  </div>
  <div>
    <h4 style="margin:6px 0">ZD-state × Rate</h4>
    <table>
      <thead><tr><th>from \\ to</th><th>low</th><th>mid</th><th>high</th></tr></thead>
      <tbody>{_build_causal_matrix_rows_zd((causal_influence.get('matrix_zd_rate') or {}))}</tbody>
    </table>
  </div>
  <div>
    <h4 style="margin:6px 0">Stability × Rate</h4>
    <table>
      <thead><tr><th>from \\ to</th><th>low</th><th>mid</th><th>high</th></tr></thead>
      <tbody>{_build_causal_matrix_rows_band((causal_influence.get('matrix_stability_rate') or {}))}</tbody>
    </table>
  </div>
</div>
<table>
  <thead><tr><th>date</th><th>zd_state</th><th>stability</th><th>rate</th><th>drift_7d</th><th>risk_flags</th></tr></thead>
  <tbody>{_build_causal_trigger_rows((causal_influence.get('points') or []))}</tbody>
</table>
</div>

<div class="sec"><h3>Causal Evolution Map (7d)</h3>
<div class="kpi">
  <div class="card"><div>causal_bias_avg_7d</div><div class="v">{_to_float(causal_evolution_map.get('causal_bias_avg_7d', 0.0), 0.0):+.4f}</div></div>
  <div class="card"><div>causal_speed_avg_7d</div><div class="v">{_to_float(causal_evolution_map.get('causal_speed_avg_7d', 1.0), 1.0):.4f}</div></div>
  <div class="card"><div>vector_score_stability_avg_7d</div><div class="v">{_to_float(causal_evolution_map.get('vector_score_stability_avg_7d', 0.0), 0.0):+.4f}</div></div>
  <div class="card"><div>vector_delta_drift_avg_7d</div><div class="v">{_to_float(causal_evolution_map.get('vector_delta_drift_avg_7d', 0.0), 0.0):+.4f}</div></div>
  <div class="card"><div>vector_stability_rate_avg_7d</div><div class="v">{_to_float(causal_evolution_map.get('vector_stability_rate_avg_7d', 0.0), 0.0):+.4f}</div></div>
  <div class="card"><div>positive_bias_streak</div><div class="v">{_to_int(causal_evolution_map.get('positive_bias_streak', 0), 0)}</div></div>
  <div class="card"><div>negative_bias_streak</div><div class="v">{_to_int(causal_evolution_map.get('negative_bias_streak', 0), 0)}</div></div>
</div>
<canvas id="causalEvolutionMapChart" width="980" height="170" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>mode</th><th>bias</th><th>speed_factor</th><th>vector.score→stability</th><th>vector.delta→drift</th><th>vector.stability→rate</th></tr></thead>
  <tbody>{_build_causal_evolution_map_rows((causal_evolution_map.get('entries') or []))}</tbody>
</table>
</div>

<div class="sec"><h3>Causal Credit Summary (7d / 30d)</h3>
<div class="kpi">
  <div class="card"><div>rows_7d</div><div class="v">{_to_int(causal_credit_summary.get('rows_7d', 0), 0)}</div></div>
  <div class="card"><div>rows_30d</div><div class="v">{_to_int(causal_credit_summary.get('rows_30d', 0), 0)}</div></div>
  <div class="card"><div>avg_credit_stability_7d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_stability_7d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_drift_7d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_drift_7d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_spike_7d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_spike_7d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_total_7d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_total_7d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_stability_30d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_stability_30d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_drift_30d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_drift_30d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_spike_30d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_spike_30d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>avg_credit_total_30d</div><div class="v">{_to_float(causal_credit_summary.get('avg_credit_total_30d', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>causal_credit_score_latest</div><div class="v">{_to_float(trace_causal_estimator.get('score', 0.0), 0.0):+.4f}</div></div>
  <div class="card"><div>causal_credit_confidence</div><div class="v">{_to_float(trace_causal_estimator.get('confidence', 0.2), 0.2):.4f}</div></div>
  <div class="card"><div>delta_rule_update_rate_applied</div><div class="v">{_to_float(trace_causal_estimator.get('delta_rule_update_rate', 0.0), 0.0):+.4f}</div></div>
  <div class="card"><div>lag(score→stability, +1d)</div><div class="v">{_to_float(causal_lag.get('score_to_stability_lag1', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>lag(delta→drift, +1d)</div><div class="v">{_to_float(causal_lag.get('delta_to_drift_lag1', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>lag(stability→rate, +1d)</div><div class="v">{_to_float(causal_lag.get('stability_to_rate_lag1', 0.0), 0.0):+.3f}</div></div>
</div>
<canvas id="causalCreditMiniTrendChart" width="980" height="170" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th colspan="2">positive_credit_top3 (7d)</th></tr></thead>
      <tbody>{_build_credit_rank_rows((causal_credit_summary.get('positive_credit_top3_7d') or []), "no positive credit")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th colspan="2">negative_credit_top3 (7d)</th></tr></thead>
      <tbody>{_build_credit_rank_rows((causal_credit_summary.get('negative_credit_top3_7d') or []), "no negative credit")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th colspan="2">factors_avg (7d)</th></tr></thead>
      <tbody>
        <tr><td>avg_stability_factor_7d</td><td>{_to_float(causal_credit_summary.get('avg_stability_factor_7d', 0.0), 0.0):.4f}</td></tr>
        <tr><td>avg_drift_factor_7d</td><td>{_to_float(causal_credit_summary.get('avg_drift_factor_7d', 0.0), 0.0):.4f}</td></tr>
        <tr><td>avg_spike_factor_7d</td><td>{_to_float(causal_credit_summary.get('avg_spike_factor_7d', 0.0), 0.0):.4f}</td></tr>
        <tr><td>avg_final_rate_7d</td><td>{_to_float(causal_credit_summary.get('avg_final_rate_7d', 0.0), 0.0):.4f}</td></tr>
      </tbody>
    </table>
  </div>
</div>
<table>
  <thead><tr><th colspan="4">causal_estimator_trend (7d)</th></tr></thead>
  <thead><tr><th>date</th><th>score</th><th>confidence</th><th>delta_rate</th></tr></thead>
  <tbody>{_build_causal_estimator_trend_rows(causal_estimator_trend)}</tbody>
</table>
</div>

<div class="sec"><h3>Decision Trace Components Heatmap (7–14 days)</h3>
{_build_components_heatmap(history)}
</div>

<div class="sec"><h3>Weight Evolution Timeline (7–14 days)</h3>
<canvas id="weightEvolutionChart" width="980" height="220" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>drift_variance</th><th>Δ</th><th>match_rate</th><th>Δ</th><th>role_ratio_diff</th><th>Δ</th><th>revision_recent</th><th>Δ</th><th>failure_count_recent</th><th>Δ</th></tr></thead>
  <tbody>{_build_weight_timeline_rows(history)}</tbody>
</table>
</div>

<div class="sec"><h3>Alpha Timeline (7–14 days)</h3>
<canvas id="alphaTimelineChart" width="980" height="180" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>alpha_old</th><th>alpha_new</th><th>reason</th></tr></thead>
  <tbody>{_build_alpha_timeline_rows(history)}</tbody>
</table>
</div>

<div class="sec"><h3>Mini Decision Trace (v1.8-B)</h3>
<canvas id="miniDecisionTraceChart" width="980" height="180" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>mini_id</th><th>role</th><th>policy_score</th><th>policy_bonus</th><th>selector_score</th><th>elite</th><th>retire</th></tr></thead>
  <tbody>{_build_mini_trace_rows(mini_trace)}</tbody>
</table>
</div>

<div class="sec"><h3>Mini Trace Health</h3>
<div class="kpi">
  <div class="card"><div>health_ok</div><div class="v {mini_health_class}">{str(mini_health_ok).lower()}</div></div>
  <div class="card"><div>warnings</div><div class="v">{len(mini_health_warnings) if isinstance(mini_health_warnings, list) else 0}</div></div>
  <div class="card"><div>errors</div><div class="v">{len(mini_health_errors) if isinstance(mini_health_errors, list) else 0}</div></div>
  <div class="card"><div>last_check</div><div>{mini_health_ts}</div></div>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th>errors</th></tr></thead>
      <tbody>{_build_string_list_rows(mini_health_errors if isinstance(mini_health_errors, list) else [], "no errors")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th>warnings</th></tr></thead>
      <tbody>{_build_string_list_rows(mini_health_warnings if isinstance(mini_health_warnings, list) else [], "no warnings")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th colspan="2">stats</th></tr></thead>
      <tbody>{_build_kv_rows(mini_health_stats, "{v}")}</tbody>
    </table>
  </div>
</div>
</div>

<div class="sec"><h3>Mini Feedback (v1.9)</h3>
<div class="kpi">
  <div class="card"><div>feedback_applied</div><div class="v {'ok' if mini_feedback_applied else 'warn'}">{str(mini_feedback_applied).lower()}</div></div>
  <div class="card"><div>beta</div><div class="v">{mini_feedback_beta:.3f}</div></div>
  <div class="card"><div>sensor_stability_latest</div><div class="v">{mini_feedback_sensor_latest:.3f}</div></div>
  <div class="card"><div>sensor_stability_avg_7d</div><div class="v">{mini_feedback_sensor_avg_7d:.3f}</div></div>
  <div class="card"><div>law_template_source</div><div class="v {'info' if mini_feedback_template_source == 'external' else 'ok'}">{mini_feedback_template_source}</div></div>
  <div class="card"><div>external_ratio</div><div class="v">{mini_feedback_template_external_ratio:.3f}</div></div>
  <div class="card"><div>guard_reasons</div><div>{", ".join(str(x) for x in mini_feedback_guard) if mini_feedback_guard else "-"}</div></div>
</div>
<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th colspan="2">inputs</th></tr></thead>
      <tbody>{_build_kv_rows(mini_feedback_inputs, "{v}")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th colspan="2">mini_success_components</th></tr></thead>
      <tbody>{_build_kv_rows(mini_feedback_comp, "{v}")}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th colspan="2">weight_delta</th></tr></thead>
      <tbody>{_build_kv_rows(mini_feedback_delta, "{v}")}</tbody>
    </table>
  </div>
</div>
<div style="display:grid;grid-template-columns:1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th colspan="2">law_template_source_summary</th></tr></thead>
      <tbody>{_build_kv_rows(mini_feedback_template_counts, "{v}")}</tbody>
    </table>
  </div>
</div>
<div style="display:grid;grid-template-columns:1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th colspan="2">sensor_stability_summary</th></tr></thead>
      <tbody>
        <tr><td>latest</td><td>{mini_feedback_sensor_latest:.6f}</td></tr>
        <tr><td>avg_7d</td><td>{mini_feedback_sensor_avg_7d:.6f}</td></tr>
        <tr><td>min</td><td>{mini_feedback_sensor_min:.6f}</td></tr>
        <tr><td>max</td><td>{mini_feedback_sensor_max:.6f}</td></tr>
        <tr><td>count</td><td>{mini_feedback_sensor_count}</td></tr>
      </tbody>
    </table>
  </div>
</div>
</div>

<div class="sec"><h3>Mini Feedback Trend (14 days)</h3>
<canvas id="miniFeedbackTrendChart" width="980" height="180" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th>date</th><th>applied</th><th>beta</th><th>guard</th></tr></thead>
      <tbody>{_build_mini_feedback_timeline_rows(history)}</tbody>
    </table>
  </div>
  <div>
    <table>
      <thead><tr><th>guard_reason</th><th>count(14d)</th></tr></thead>
      <tbody>{_build_mini_feedback_guard_rows(history)}</tbody>
    </table>
  </div>
</div>
<div style="display:grid;grid-template-columns:1fr;gap:10px">
  <div>
    <table>
      <thead><tr><th>law_template_source</th><th>count(14d)</th></tr></thead>
      <tbody>{_build_mini_feedback_source_rows(history)}</tbody>
    </table>
  </div>
</div>
</div>

<div class="sec"><h3>Evolution Control (v2.0)</h3>
<div class="kpi">
  <div class="card"><div>mode</div><div class="v">{evo_mode}</div></div>
  <div class="card"><div>evolution_speed</div><div class="v {'warn' if evo_speed == 'slowdown' else ('ng' if evo_speed == 'freeze' else 'ok') }">{evo_speed}</div></div>
  <div class="card"><div>evolution_speed_reason</div><div>{evo_speed_reason or '-'}</div></div>
  <div class="card"><div>evolution_speed_reason_flip_level</div><div class="v {'ng' if evo_speed_reason_flip_level == 'flip_freq_lv2' else ('warn' if evo_speed_reason_flip_level == 'flip_freq_lv1' else 'ok')}">{evo_speed_reason_flip_level}</div></div>
  <div class="card"><div>rule_update_rate</div><div class="v {'warn' if evo_rule_update_rate < 1.0 and evo_rule_update_rate > 0 else ('ng' if evo_rule_update_rate == 0 else 'ok')}">{evo_rule_update_rate:.3f}</div></div>
  <div class="card"><div>rule_update_rate_reason</div><div>{evo_rule_update_rate_reason or '-'}</div></div>
  <div class="card"><div>freeze</div><div class="v {'ng' if evo_freeze else 'ok'}">{str(evo_freeze).lower()}</div></div>
  <div class="card"><div>beta_target</div><div class="v">{_to_float(evo_targets.get('beta', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>alpha_target</div><div class="v">{_to_float(evo_targets.get('alpha', 0.0), 0.0):.3f}</div></div>
  <div class="card"><div>law_dependency</div><div class="v {'info' if evo_law_dependency == 'external-dominant' else ('warn' if evo_law_dependency == 'mixed' else 'ok')}">{evo_law_dependency}</div></div>
  <div class="card"><div>reasoning_stability</div><div class="v {'ng' if evo_reasoning_stability == 'low' else ('warn' if evo_reasoning_stability == 'mid' else 'ok')}">{evo_reasoning_stability}</div></div>
  <div class="card"><div>reasoning_stability_latest</div><div class="v">{evo_reasoning_stability_latest:.3f}</div></div>
  <div class="card"><div>reasoning_stability_avg_7d</div><div class="v">{evo_reasoning_stability_avg_7d:.3f}</div></div>
  <div class="card"><div>reasoning_instability</div><div class="v {'ng' if evo_reasoning_instability else 'ok'}">{str(evo_reasoning_instability).lower()}</div></div>
  <div class="card"><div>law_source_latest</div><div>{evo_law_source_latest}</div></div>
  <div class="card"><div>external_ratio_today</div><div class="v">{evo_external_ratio_today:.3f}</div></div>
  <div class="card"><div>external_ratio_7d</div><div class="v">{evo_external_ratio_7d:.3f}</div></div>
  <div class="card"><div>external_ratio_14d</div><div class="v">{evo_external_ratio_14d:.3f}</div></div>
  <div class="card"><div>law_template_external_spike</div><div class="v {'ng' if evo_spike else 'ok'}">{str(evo_spike).lower()}</div></div>
  <div class="card"><div>causal_rate_factor</div><div class="v {'warn' if evo_causal_rate_factor < 1.0 else 'ok'}">{evo_causal_rate_factor:.3f}</div></div>
  <div class="card"><div>causal_rate_reason</div><div>{evo_causal_rate_reason or '-'}</div></div>
  <div class="card"><div>causal_speed_factor</div><div class="v {'warn' if evo_causal_speed_factor < 1.0 else 'ok'}">{evo_causal_speed_factor:.3f}</div></div>
  <div class="card"><div>causal_speed_reason</div><div>{evo_causal_speed_reason or '-'}</div></div>
  <div class="card"><div>causal_evolution_bias</div><div class="v">{evo_causal_evolution_bias:+.3f}</div></div>
  <div class="card"><div>causal_bias_run_length</div><div class="v">{evo_causal_bias_run_length}</div></div>
  <div class="card"><div>causal_bias_flip</div><div>{evo_causal_bias_flip}</div></div>
  <div class="card"><div>flip_negative_count_7d</div><div class="v">{evo_flip_negative_count_7d}</div></div>
  <div class="card"><div>flip_negative_ratio_7d</div><div class="v">{evo_flip_negative_ratio_7d:.3f}</div></div>
  <div class="card"><div>flip_negative_level_7d</div><div class="v {'ng' if evo_flip_negative_level_7d >= 2 else ('warn' if evo_flip_negative_level_7d == 1 else 'ok')}">{evo_flip_negative_level_7d}</div></div>
  <div class="card"><div>causal_speed_drop_streak</div><div class="v">{evo_causal_speed_drop_streak}</div></div>
  <div class="card"><div>causal_vector_inversion_count</div><div class="v">{evo_causal_vector_inversion_count}</div></div>
  <div class="card"><div>flip_slowdown_applied</div><div class="v {'warn' if evo_causal_flip_slowdown_applied else 'ok'}">{str(evo_causal_flip_slowdown_applied).lower()}</div></div>
  <div class="card"><div>lag_score→stability</div><div class="v">{evo_lag_score_stability:+.3f}</div></div>
  <div class="card"><div>lag_delta→drift</div><div class="v">{evo_lag_delta_drift:+.3f}</div></div>
  <div class="card"><div>lag_stability→rate</div><div class="v">{evo_lag_stability_rate:+.3f}</div></div>
  <div class="card"><div>causal_effect(score→stability)</div><div class="v">{evo_causal_effect_score_stability:+.3f}</div></div>
  <div class="card"><div>causal_effect(delta→drift)</div><div class="v">{evo_causal_effect_delta_drift:+.3f}</div></div>
  <div class="card"><div>causal_effect(stability→rate)</div><div class="v">{evo_causal_effect_stability_rate:+.3f}</div></div>
  <div class="card"><div>causal_confidence_latest</div><div class="v">{evo_causal_confidence_latest:.3f}</div></div>
  <div class="card"><div>causal_confidence_avg_7d</div><div class="v">{evo_causal_confidence_avg_7d:.3f}</div></div>
  <div class="card"><div>causal_vector(score,delta,rate)</div><div style="font-size:12px">{_to_float(evo_causal_vector.get('score_stability', 0.0), 0.0):+.3f}, {_to_float(evo_causal_vector.get('delta_drift', 0.0), 0.0):+.3f}, {_to_float(evo_causal_vector.get('stability_rate', 0.0), 0.0):+.3f}</div></div>
  <div class="card"><div>causal_bias_negative_run</div><div class="v {'ng' if evo_causal_bias_negative_run else 'ok'}">{str(evo_causal_bias_negative_run).lower()}</div></div>
  <div class="card"><div>causal_bias_flip_negative</div><div class="v {'ng' if evo_causal_bias_flip_negative else 'ok'}">{str(evo_causal_bias_flip_negative).lower()}</div></div>
  <div class="card"><div>causal_speed_drop</div><div class="v {'warn' if evo_causal_speed_drop else 'ok'}">{str(evo_causal_speed_drop).lower()}</div></div>
  <div class="card"><div>causal_vector_inversion</div><div class="v {'ng' if evo_causal_vector_inversion else 'ok'}">{str(evo_causal_vector_inversion).lower()}</div></div>
  <div class="card"><div>causal_flip_negative_high_frequency</div><div class="v {'ng' if evo_causal_flip_negative_high_frequency else 'ok'}">{str(evo_causal_flip_negative_high_frequency).lower()}</div></div>
  <div class="card"><div>reason</div><div>{evo_reason or "-"}</div></div>
  <div class="card"><div>risk_flags</div><div>{", ".join(str(x) for x in evo_risk_flags) if evo_risk_flags else "-"}</div></div>
</div>
<div class="card" style="margin-bottom:10px">
  <div style="font-weight:700;margin-bottom:6px">Recent Profile Changes</div>
  {profile_changes_timeline}
</div>
<canvas id="evolutionControlChart" width="980" height="180" style="border:1px solid #e1e7f0;background:#fff;border-radius:8px;"></canvas>
<table>
  <thead><tr><th>date</th><th>mode</th><th>evolution_speed</th><th>beta_target</th><th>alpha_target</th><th>law_dependency</th><th>external_7d</th><th>external_14d</th><th>external_spike</th><th>reasoning_stability</th><th>reasoning_latest</th><th>reasoning_avg_7d</th><th>reasoning_instability</th><th>freeze</th><th>evolution_speed_reason</th><th>reason</th></tr></thead>
  <tbody>{_build_evolution_timeline_rows(history)}</tbody>
</table>
<table>
  <thead><tr><th>date</th><th>causal_bias_flip</th><th>flip_negative_level</th><th>slowdown_applied</th></tr></thead>
  <tbody>{_build_flip_negative_trend_rows(history)}</tbody>
</table>
</div>
<script>
const TRACE = {json.dumps(trace_series, ensure_ascii=False)};
const WEIGHTS = {json.dumps(weight_series, ensure_ascii=False)};
const ALPHA = {json.dumps(alpha_series, ensure_ascii=False)};
const MINI_TRACE = {json.dumps(mini_trace_series, ensure_ascii=False)};
const MINI_FEEDBACK = {json.dumps(mini_feedback_series, ensure_ascii=False)};
const EVOLUTION = {json.dumps(evolution_series, ensure_ascii=False)};
const ZD_RATE = {json.dumps(zero_drift_rate_correlation, ensure_ascii=False)};
const CAUSAL_EST = {json.dumps(causal_estimator_trend, ensure_ascii=False)};
const CAUSAL_EV_MAP = {json.dumps(causal_evolution_map, ensure_ascii=False)};
const PD3TREND = {json.dumps(pd3_weight_trend, ensure_ascii=False)};
const GITHUB_SYNC_TREND = {json.dumps(github_sync_trend, ensure_ascii=False)};
const CONVERGENCE_TRACE = {json.dumps(convergence_trace, ensure_ascii=False)};
const CONV_STAB_TREND = {json.dumps(convergence_stability_trend, ensure_ascii=False)};
const CONV_DRIFT_TREND = {json.dumps(conv_drift_trend, ensure_ascii=False)};
const CONV_CIV_TREND = {json.dumps(conv_civ_trend_data, ensure_ascii=False)};
const PAR_INT_TREND = {json.dumps(parallel_integration_trend, ensure_ascii=False)};
function drawTraceChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const scores = (data.weighted_scores || []).map(v => Number(v) || 0);
  const shifts = (data.final_shifts || []).map(v => Number(v) || 0);
  const sensor = (data.drift_sensor || []).map(v => Number(v) || 0);
  const variance = (data.variance_sensor || []).map(v => Number(v) || 0);
  const contradiction = (data.contradiction_sensor || []).map(v => Number(v) || 0);
  const n = Math.min(scores.length, shifts.length);
  if (n < 2) return;
  const sensorSafe = Array.from({{length: n}}, (_, i) => Number(sensor[i]) || 0);
  const varianceSafe = Array.from({{length: n}}, (_, i) => Number(variance[i]) || 0);
  const contradictionSafe = Array.from({{length: n}}, (_, i) => Number(contradiction[i]) || 0);

  const all = [...scores.slice(0, n), ...shifts.slice(0, n), ...sensorSafe, ...varianceSafe, ...contradictionSafe];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  // baseline
  ctx.beginPath();
  ctx.strokeStyle = "rgba(120,120,120,0.25)";
  ctx.lineWidth = 1;
  ctx.moveTo(0, h / 2);
  ctx.lineTo(w, h / 2);
  ctx.stroke();

  function drawLine(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.4;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  drawLine(scores, "rgba(78,121,167,0.85)");   // weighted_score
  drawLine(shifts, "rgba(242,142,43,0.85)");   // final_shift_minutes
  drawLine(sensorSafe, "rgba(89,161,79,0.85)");    // drift_sensor
  drawLine(varianceSafe, "rgba(156,117,95,0.85)"); // variance_sensor
  drawLine(contradictionSafe, "rgba(186,176,171,0.95)"); // contradiction_sensor

  // legend
  ctx.fillStyle = "rgba(78,121,167,0.9)";
  ctx.fillRect(10, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.font = "12px Segoe UI";
  ctx.fillText("Weighted Score", 26, 17);
  ctx.fillStyle = "rgba(242,142,43,0.9)";
  ctx.fillRect(150, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.fillText("Final Shift (min)", 166, 17);
  ctx.fillStyle = "rgba(89,161,79,0.9)";
  ctx.fillRect(300, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.fillText("Drift Sensor", 316, 17);
  ctx.fillStyle = "rgba(156,117,95,0.9)";
  ctx.fillRect(430, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.fillText("Variance Sensor", 446, 17);
  ctx.fillStyle = "rgba(186,176,171,0.95)";
  ctx.fillRect(570, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.fillText("Contradiction Sensor", 586, 17);
}}
drawTraceChart("decisionTraceChart", TRACE);

function drawWeightChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const k1 = (data.drift_variance || []).map(v => Number(v) || 0);
  const k2 = (data.match_rate || []).map(v => Number(v) || 0);
  const k3 = (data.role_ratio_diff || []).map(v => Number(v) || 0);
  const k4 = (data.revision_recent || []).map(v => Number(v) || 0);
  const k5 = (data.failure_count_recent || []).map(v => Number(v) || 0);
  const d1 = (data.drift_variance_delta || []).map(v => Number(v) || 0);
  const d2 = (data.match_rate_delta || []).map(v => Number(v) || 0);
  const d3 = (data.role_ratio_diff_delta || []).map(v => Number(v) || 0);
  const d4 = (data.revision_recent_delta || []).map(v => Number(v) || 0);
  const d5 = (data.failure_count_recent_delta || []).map(v => Number(v) || 0);
  const n = Math.min(k1.length, k2.length, k3.length, k4.length, k5.length);
  if (n < 2) return;
  const all = [...k1, ...k2, ...k3, ...k4, ...k5, ...d1, ...d2, ...d3, ...d4, ...d5];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.4;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(k1, "rgba(89,161,79,0.85)");
  draw(k2, "rgba(78,121,167,0.85)");
  draw(k3, "rgba(156,117,95,0.85)");
  draw(k4, "rgba(242,142,43,0.85)");
  draw(k5, "rgba(186,176,171,0.95)");
  draw(d1, "rgba(89,161,79,0.35)");
  draw(d2, "rgba(78,121,167,0.35)");
  draw(d3, "rgba(156,117,95,0.35)");
  draw(d4, "rgba(242,142,43,0.35)");
  draw(d5, "rgba(186,176,171,0.45)");
}}
drawWeightChart("weightEvolutionChart", WEIGHTS);

function drawAlphaChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const oldA = (data.alpha_old || []).map(v => Number(v) || 0);
  const newA = (data.alpha_new || []).map(v => Number(v) || 0);
  const n = Math.min(oldA.length, newA.length);
  if (n < 2) return;
  const all = [...oldA, ...newA];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.4;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(oldA, "rgba(78,121,167,0.55)");
  draw(newA, "rgba(89,161,79,0.9)");
}}
drawAlphaChart("alphaTimelineChart", ALPHA);

function drawMiniTraceChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const p = (data.avg_policy_score || []).map(v => Number(v) || 0);
  const b = (data.avg_policy_bonus || []).map(v => Number(v) || 0);
  const s = (data.avg_selector_score || []).map(v => Number(v) || 0);
  const n = Math.min(p.length, b.length, s.length);
  if (n < 2) return;
  const all = [...p, ...b, ...s];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.4;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}
  draw(p, "rgba(78,121,167,0.85)");
  draw(b, "rgba(89,161,79,0.85)");
  draw(s, "rgba(242,142,43,0.85)");
}}
drawMiniTraceChart("miniDecisionTraceChart", MINI_TRACE);

function drawMiniFeedbackTrendChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const applied = (data.applied || []).map(v => Number(v) || 0);
  const beta = (data.beta || []).map(v => Number(v) || 0);
  const n = Math.min(applied.length, beta.length);
  if (n < 2) return;
  const all = [...applied, ...beta];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(applied, "rgba(89,161,79,0.9)");
  draw(beta, "rgba(78,121,167,0.9)");
}}
drawMiniFeedbackTrendChart("miniFeedbackTrendChart", MINI_FEEDBACK);

function drawEvolutionControlChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const mode = (data.mode_code || []).map(v => Number(v) || 0);
  const speed = (data.speed_code || []).map(v => Number(v) || 0);
  const beta = (data.beta_target || []).map(v => Number(v) || 0);
  const alpha = (data.alpha_target || []).map(v => Number(v) || 0);
  const ext7 = (data.external_ratio_7d_avg || []).map(v => Number(v) || 0);
  const ext14 = (data.external_ratio_14d_avg || []).map(v => Number(v) || 0);
  const rsLatest = (data.reasoning_stability_latest || []).map(v => Number(v) || 0);
  const rsAvg = (data.reasoning_stability_avg_7d || []).map(v => Number(v) || 0);
  const causalRate = (data.causal_rate_factor || []).map(v => Number(v) || 0);
  const lagSS = (data.lag_score_stability || []).map(v => Number(v) || 0);
  const effSS = (data.causal_effect_score_stability || []).map(v => Number(v) || 0);
  const causalSpeed = (data.causal_speed_factor || []).map(v => Number(v) || 0);
  const causalBias = (data.causal_evolution_bias || []).map(v => Number(v) || 0);
  const biasRun = (data.causal_bias_run_length || []).map(v => Number(v) || 0);
  const speedDrop = (data.causal_speed_drop_streak || []).map(v => Number(v) || 0);
  const n = Math.min(
    mode.length, speed.length, beta.length, alpha.length,
    ext7.length, ext14.length, rsLatest.length, rsAvg.length,
    causalRate.length, lagSS.length, effSS.length, causalSpeed.length, causalBias.length,
    biasRun.length, speedDrop.length
  );
  if (n < 2) return;
  const all = [...mode, ...speed, ...beta, ...alpha, ...ext7, ...ext14, ...rsLatest, ...rsAvg, ...causalRate, ...lagSS, ...effSS, ...causalSpeed, ...causalBias, ...biasRun, ...speedDrop];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(mode, "rgba(242,142,43,0.90)");
  draw(speed, "rgba(255,152,0,0.90)");
  draw(beta, "rgba(78,121,167,0.90)");
  draw(alpha, "rgba(89,161,79,0.90)");
  draw(ext7, "rgba(123,104,238,0.85)");
  draw(ext14, "rgba(160,82,45,0.85)");
  draw(rsLatest, "rgba(46,139,87,0.85)");
  draw(rsAvg, "rgba(0,128,128,0.85)");
  draw(causalRate, "rgba(106,90,205,0.90)");
  draw(lagSS, "rgba(255,99,71,0.85)");
  draw(effSS, "rgba(199,21,133,0.85)");
  draw(causalSpeed, "rgba(255,140,0,0.90)");
  draw(causalBias, "rgba(70,130,180,0.90)");
  draw(biasRun, "rgba(165,42,42,0.75)");
  draw(speedDrop, "rgba(47,79,79,0.75)");
}}
drawEvolutionControlChart("evolutionControlChart", EVOLUTION);

function drawZeroDriftRateCorrelationChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const points = Array.isArray(data.points) ? data.points : [];
  const n = points.length;
  if (n < 2) return;

  const rate = points.map(p => Number(p.rate) || 0);
  const stability = points.map(p => Number(p.stability) || 0);
  const all = [...rate, ...stability];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);
  const bandWidth = n > 1 ? step : w;

  // state background bands (v1.2)
  for (let i = 0; i < n; i++) {{
    const state = String((points[i] && points[i].zd_state) || "normal").toLowerCase();
    let color = "rgba(150,150,150,0.18)";
    if (state === "auto") color = "rgba(80,150,255,0.24)";
    else if (state === "defrost") color = "rgba(255,150,80,0.24)";
    const x = i === 0 ? 0 : (i * step - (bandWidth / 2));
    const bw = i === 0 || i === n - 1 ? (bandWidth / 2) : bandWidth;
    ctx.fillStyle = color;
    ctx.fillRect(Math.max(0, x), 0, bw, h);
  }}

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.6;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(rate, "rgba(242,142,43,0.90)");
  draw(stability, "rgba(46,139,87,0.90)");

  // legend
  ctx.fillStyle = "rgba(242,142,43,0.90)";
  ctx.fillRect(10, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.font = "12px Segoe UI";
  ctx.fillText("Rule Update Rate", 26, 17);
  ctx.fillStyle = "rgba(46,139,87,0.90)";
  ctx.fillRect(160, 8, 10, 10);
  ctx.fillStyle = "#1f2430";
  ctx.fillText("Reasoning Stability", 176, 17);
}}
drawZeroDriftRateCorrelationChart("zeroDriftRateCorrelationChart", ZD_RATE);

function drawCausalCreditMiniTrendChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const pts = Array.isArray(data) ? data : [];
  const n = pts.length;
  if (n < 2) return;
  const score = pts.map(p => Number(p.score) || 0);
  const conf = pts.map(p => Number(p.confidence) || 0);
  const delta = pts.map(p => Number(p.delta_rate) || 0);
  const all = [...score, ...conf, ...delta];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(score, "rgba(78,121,167,0.9)");
  draw(conf, "rgba(89,161,79,0.9)");
  draw(delta, "rgba(242,142,43,0.9)");
}}
drawCausalCreditMiniTrendChart("causalCreditMiniTrendChart", CAUSAL_EST);

function drawCausalEvolutionMapChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);
  const rows = Array.isArray(data.entries) ? data.entries : [];
  const n = rows.length;
  if (n < 2) return;

  const bias = rows.map(r => Number(r.bias) || 0);
  const speed = rows.map(r => Number(r.speed) || 1);
  const s1 = rows.map(r => Number(r.score_stability) || 0);
  const s2 = rows.map(r => Number(r.delta_drift) || 0);
  const s3 = rows.map(r => Number(r.stability_rate) || 0);
  const all = [...bias, ...speed, ...s1, ...s2, ...s3];
  const minV = Math.min(...all), maxV = Math.max(...all), span = (maxV - minV) || 1;
  const step = w / (n - 1);
  const bandWidth = n > 1 ? step : w;

  for (let i = 0; i < n; i++) {{
    const mode = String((rows[i] && rows[i].mode) || "normal").toLowerCase();
    let color = "rgba(180,180,180,0.10)";
    if (mode === "slowdown") color = "rgba(80,150,255,0.16)";
    else if (mode === "freeze") color = "rgba(255,80,80,0.16)";
    else if (mode === "defrost") color = "rgba(255,165,0,0.16)";
    const x = i === 0 ? 0 : (i * step - (bandWidth / 2));
    const bw = i === 0 || i === n - 1 ? (bandWidth / 2) : bandWidth;
    ctx.fillStyle = color;
    ctx.fillRect(Math.max(0, x), 0, bw, h);
  }}

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    for (let i = 0; i < n; i++) {{
      const x = i * step;
      const y = h - ((vals[i] - minV) / span) * h;
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }}
    ctx.stroke();
  }}

  draw(bias, "rgba(33,150,243,0.95)");
  draw(speed, "rgba(255,140,0,0.95)");
  draw(s1, "rgba(46,139,87,0.9)");
  draw(s2, "rgba(220,20,60,0.85)");
  draw(s3, "rgba(106,90,205,0.9)");
}}
drawCausalEvolutionMapChart("causalEvolutionMapChart", CAUSAL_EV_MAP);

function drawParallelDecisionWeightTrendChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const a = (data.alpha || []).map(v => Number(v) || 0);
  const b = (data.beta || []).map(v => Number(v) || 0);
  const g = (data.gamma || []).map(v => Number(v) || 0);
  const qs = (data.quality_stability || []).map(v => Number(v) || 0);
  const qd = (data.quality_drift || []).map(v => Number(v) || 0);
  const qr = (data.quality_risk || []).map(v => Number(v) || 0);
  const n = Math.min(a.length, b.length, g.length, qs.length, qd.length, qr.length);
  if (n < 2) return;

  const pad = 18;
  const minV = Math.min(...a, ...b, ...g, ...qs, ...qd, ...qr, 0.0);
  const maxV = Math.max(...a, ...b, ...g, ...qs, ...qd, ...qr, 1.2);
  const rng = Math.max(0.001, maxV - minV);
  const x = i => pad + (i * (w - pad * 2) / (n - 1));
  const y = v => h - pad - ((v - minV) / rng) * (h - pad * 2);

  function draw(vals, color, dashed) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.setLineDash(dashed ? [5, 4] : []);
    for (let i = 0; i < vals.length; i++) {{
      const px = x(i), py = y(vals[i]);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }}
    ctx.stroke();
    ctx.setLineDash([]);
  }}

  // Weights (solid)
  draw(a, "rgba(220,20,60,0.95)", false);
  draw(b, "rgba(65,105,225,0.95)", false);
  draw(g, "rgba(46,139,87,0.95)", false);
  // Quality summary (dashed overlay)
  draw(qs, "rgba(220,20,60,0.55)", true);
  draw(qd, "rgba(65,105,225,0.55)", true);
  draw(qr, "rgba(46,139,87,0.55)", true);
}}
drawParallelDecisionWeightTrendChart("parallelDecisionWeightTrendChart", PD3TREND);

function drawParallelDecisionLrTrendChart(canvasId, data) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0, 0, w, h);

  const la = (data.lr_alpha || []).map(v => Number(v) || 0);
  const lb = (data.lr_beta || []).map(v => Number(v) || 0);
  const lg = (data.lr_gamma || []).map(v => Number(v) || 0);
  const n = Math.min(la.length, lb.length, lg.length);
  if (n < 2) return;

  const pad = 14;
  const minV = Math.min(...la, ...lb, ...lg, 0.0);
  const maxV = Math.max(...la, ...lb, ...lg, 0.1);
  const rng = Math.max(0.001, maxV - minV);
  const x = i => pad + (i * (w - pad * 2) / (n - 1));
  const y = v => h - pad - ((v - minV) / rng) * (h - pad * 2);

  function draw(vals, color) {{
    ctx.beginPath();
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    for (let i = 0; i < vals.length; i++) {{
      const px = x(i), py = y(vals[i]);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }}
  draw(la, "rgba(220,20,60,0.95)");
  draw(lb, "rgba(65,105,225,0.95)");
  draw(lg, "rgba(46,139,87,0.95)");
}}
drawParallelDecisionLrTrendChart("parallelDecisionLrTrendChart", PD3TREND);

function drawConvergenceTraceChart(canvasId, data) {{
  const canvas = document.getElementById(canvasId);
  if (!canvas || !data) return;
  const rows = Array.isArray(data.iterations) ? data.iterations : [];
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  if (!rows.length) return;
  const pad = 28;
  const x = (i) => pad + (w - pad * 2) * (rows.length <= 1 ? 0 : i / (rows.length - 1));
  const y = (v) => h - pad - (h - pad * 2) * (Math.max(0, Math.min(1, Number(v) || 0)));
  ctx.strokeStyle = "#d5deea";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, y(0)); ctx.lineTo(w - pad, y(0)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(0.5)); ctx.lineTo(w - pad, y(0.5)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(1)); ctx.lineTo(w - pad, y(1)); ctx.stroke();

  const drawLine = (key, color) => {{
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < rows.length; i++) {{
      const px = x(i), py = y(rows[i][key]);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }};
  drawLine("drift", "rgba(220,20,60,0.95)");
  drawLine("coherence", "rgba(65,105,225,0.95)");

  for (let i = 0; i < rows.length; i++) {{
    const contrad = Number(rows[i].contradiction_count || 0);
    const px = x(i), py = y(rows[i].drift);
    ctx.fillStyle = contrad > 0 ? "#e53935" : "#2e7d32";
    ctx.beginPath();
    ctx.arc(px, py, 3.2, 0, Math.PI * 2);
    ctx.fill();
  }}
}}
drawConvergenceTraceChart("convergenceTraceChart", CONVERGENCE_TRACE);

function drawConvergenceStabilityTrendChart(canvasId, trend) {{
  const canvas = document.getElementById(canvasId);
  if (!canvas || !trend) return;
  const labels = trend.labels || [];
  const stability = trend.stability || [];
  const finalQuality = trend.final_quality || [];
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  if (!labels.length) return;
  const pad = 26;
  const x = (i) => pad + (w - pad * 2) * (labels.length <= 1 ? 0 : i / (labels.length - 1));
  const y = (v) => h - pad - (h - pad * 2) * (Math.max(0, Math.min(1, Number(v) || 0)));
  ctx.strokeStyle = "#d5deea";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, y(0)); ctx.lineTo(w - pad, y(0)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(0.5)); ctx.lineTo(w - pad, y(0.5)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(1)); ctx.lineTo(w - pad, y(1)); ctx.stroke();
  const drawLine = (vals, color) => {{
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < vals.length; i++) {{
      const px = x(i), py = y(vals[i]);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }};
  drawLine(stability, "rgba(46,139,87,0.95)");
  drawLine(finalQuality, "rgba(65,105,225,0.95)");
}}
drawConvergenceStabilityTrendChart("convergenceStabilityTrendChart", CONV_STAB_TREND);

function drawConvergenceDriftTrendChart(canvasId, trend) {{
  const canvas = document.getElementById(canvasId);
  if (!canvas || !trend) return;
  const labels = trend.labels || [];
  const likelihood = trend.likelihood || [];
  const levels = trend.levels || [];
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  if (!labels.length) return;
  const pad = 26;
  const x = (i) => pad + (w - pad * 2) * (labels.length <= 1 ? 0 : i / (labels.length - 1));
  const y = (v) => h - pad - (h - pad * 2) * (Math.max(0, Math.min(1, Number(v) || 0)));
  ctx.strokeStyle = "#d5deea";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, y(0)); ctx.lineTo(w - pad, y(0)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(0.5)); ctx.lineTo(w - pad, y(0.5)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(1)); ctx.lineTo(w - pad, y(1)); ctx.stroke();
  ctx.strokeStyle = "rgba(123,31,162,0.9)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let i = 0; i < likelihood.length; i++) {{
    const px = x(i), py = y(likelihood[i]);
    if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
  }}
  ctx.stroke();
  for (let i = 0; i < likelihood.length; i++) {{
    const px = x(i), py = y(likelihood[i]);
    const lv = String(levels[i] || "Low");
    let c = "#2e7d32";
    if (lv === "Medium") c = "#ef6c00";
    else if (lv === "High") c = "#c62828";
    ctx.fillStyle = c;
    ctx.beginPath();
    ctx.arc(px, py, 3.5, 0, Math.PI * 2);
    ctx.fill();
  }}
}}
drawConvergenceDriftTrendChart("convergenceDriftTrendChart", CONV_DRIFT_TREND);

function drawCivilizationInsightTrendChart(canvasId, trend) {{
  const canvas = document.getElementById(canvasId);
  if (!canvas || !trend) return;
  const labels = Array.isArray(trend.labels) ? trend.labels : [];
  const diversity = Array.isArray(trend.diversity_risk) ? trend.diversity_risk : [];
  const bias = Array.isArray(trend.bias_risk) ? trend.bias_risk : [];
  const pressure = Array.isArray(trend.pressure_risk) ? trend.pressure_risk : [];
  const stability = Array.isArray(trend.overall_stability) ? trend.overall_stability : [];
  const n = Math.min(labels.length, diversity.length, bias.length, pressure.length, stability.length);
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  if (n < 2) return;
  const pad = 26;
  const x = (i) => pad + (w - pad * 2) * (i / (n - 1));
  const y = (v) => h - pad - (h - pad * 2) * (Math.max(0, Math.min(1, Number(v) || 0)));
  ctx.strokeStyle = "#d5deea";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, y(0)); ctx.lineTo(w - pad, y(0)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(0.5)); ctx.lineTo(w - pad, y(0.5)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(1)); ctx.lineTo(w - pad, y(1)); ctx.stroke();

  function drawLine(vals, color) {{
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {{
      const px = x(i), py = y(vals[i]);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }}
  drawLine(diversity, "rgba(220,20,60,0.95)");
  drawLine(bias, "rgba(255,140,0,0.95)");
  drawLine(pressure, "rgba(106,90,205,0.95)");
  drawLine(stability, "rgba(46,139,87,0.95)");
}}
drawCivilizationInsightTrendChart("civilizationInsightTrendChart", CONV_CIV_TREND);

function drawParallelIntegrationTrendChart(canvasId, trend) {{
  const canvas = document.getElementById(canvasId);
  if (!canvas || !trend) return;
  const labels = Array.isArray(trend.labels) ? trend.labels : [];
  const merges = Array.isArray(trend.integration_merges) ? trend.integration_merges : [];
  const pre = Array.isArray(trend.pre_group_count) ? trend.pre_group_count : [];
  const post = Array.isArray(trend.group_count) ? trend.group_count : [];
  const mean = Array.isArray(trend.centroid_distance_mean_avg) ? trend.centroid_distance_mean_avg : [];
  const std = Array.isArray(trend.centroid_distance_std_avg) ? trend.centroid_distance_std_avg : [];
  const n = Math.min(labels.length, merges.length, pre.length, post.length, mean.length, std.length);
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#fff";
  ctx.fillRect(0, 0, w, h);
  if (n < 2) return;
  const pad = 26;
  const x = (i) => pad + (w - pad * 2) * (i / (n - 1));
  const all = [];
  for (let i = 0; i < n; i++) {{
    all.push(Number(merges[i]) || 0);
    all.push(Number(pre[i]) || 0);
    all.push(Number(post[i]) || 0);
    all.push(Number(mean[i]) || 0);
    all.push(Number(std[i]) || 0);
  }}
  const minV = Math.min(...all);
  const maxV = Math.max(...all);
  const span = (maxV - minV) || 1;
  const y = (v) => h - pad - (h - pad * 2) * ((Number(v) - minV) / span);
  ctx.strokeStyle = "#d5deea";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, y(minV)); ctx.lineTo(w - pad, y(minV)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y((minV + maxV) / 2)); ctx.lineTo(w - pad, y((minV + maxV) / 2)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(maxV)); ctx.lineTo(w - pad, y(maxV)); ctx.stroke();

  function draw(vals, color) {{
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {{
      const px = x(i), py = y(vals[i]);
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }}
    ctx.stroke();
  }}
  draw(merges, "rgba(123,31,162,0.95)");
  draw(pre, "rgba(220,20,60,0.80)");
  draw(post, "rgba(46,139,87,0.90)");
  draw(mean, "rgba(65,105,225,0.85)");
  draw(std, "rgba(255,140,0,0.85)");
}}
drawParallelIntegrationTrendChart("parallelIntegrationTrendChart", PAR_INT_TREND);

function drawGithubSyncTrendChart(canvasId, trend) {{
  const canvas = document.getElementById(canvasId);
  if (!canvas || !trend) return;
  const labels = trend.labels || [];
  const vals = trend.values || [];
  const status = trend.statuses || [];
  const ctx = canvas.getContext("2d");
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.fillStyle = "#ffffff";
  ctx.fillRect(0, 0, w, h);
  const pad = 28;
  const x = (i) => pad + (w - pad * 2) * (labels.length <= 1 ? 0 : i / (labels.length - 1));
  const y = (v) => h - pad - (h - pad * 2) * (Math.max(0, Math.min(1, Number(v) || 0)));
  ctx.strokeStyle = "#d5deea";
  ctx.lineWidth = 1;
  ctx.beginPath(); ctx.moveTo(pad, y(0)); ctx.lineTo(w - pad, y(0)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(0.5)); ctx.lineTo(w - pad, y(0.5)); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(pad, y(1)); ctx.lineTo(w - pad, y(1)); ctx.stroke();
  ctx.strokeStyle = "rgba(80,120,220,0.9)";
  ctx.lineWidth = 2;
  ctx.beginPath();
  for (let i = 0; i < vals.length; i++) {{
    const px = x(i), py = y(vals[i]);
    if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
  }}
  ctx.stroke();
  for (let i = 0; i < vals.length; i++) {{
    const px = x(i), py = y(vals[i]);
    const st = String(status[i] || "unknown");
    let c = "#9aa7b8";
    if (st === "pushed") c = "#2e7d32";
    else if (st === "no_changes") c = "#1565c0";
    else if (st === "skipped" || st === "dry_run") c = "#ef6c00";
    ctx.fillStyle = c;
    ctx.beginPath();
    ctx.arc(px, py, 3.5, 0, Math.PI * 2);
    ctx.fill();
  }}
}}
drawGithubSyncTrendChart("githubSyncTrendChart", GITHUB_SYNC_TREND);
</script>
</body></html>"""
    out.write_text(html, encoding="utf-8")
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Build Scheduler OS dashboard.")
    p.add_argument("--status-json", default=str(DEFAULT_STATUS_PATH))
    p.add_argument("--heal-json", default=str(DEFAULT_HEAL_PATH))
    p.add_argument("--plan-json", default=str(DEFAULT_PLAN_PATH))
    p.add_argument("--apply-json", default=str(DEFAULT_APPLY_PATH))
    p.add_argument("--history-jsonl", default=str(DEFAULT_HISTORY_PATH))
    p.add_argument("--mini-trace-jsonl", default=str(DEFAULT_MINI_TRACE_PATH))
    p.add_argument("--mini-trace-health-json", default=str(DEFAULT_MINI_TRACE_HEALTH_PATH))
    p.add_argument("--mini-feedback-json", default=str(DEFAULT_MINI_FEEDBACK_PATH))
    p.add_argument("--evolution-control-json", default=str(DEFAULT_EVOLUTION_CONTROL_PATH))
    p.add_argument("--causal-credit-log-jsonl", default=str(DEFAULT_CAUSAL_CREDIT_LOG_PATH))
    p.add_argument("--causal-evolution-log-jsonl", default=str(DEFAULT_CAUSAL_EVOLUTION_LOG_PATH))
    p.add_argument("--parallel-decision-v02-json", default=str(DEFAULT_PARALLEL_DECISION_V02_PATH))
    p.add_argument("--parallel-decision-v03-json", default=str(DEFAULT_PARALLEL_DECISION_V03_PATH))
    p.add_argument("--parallel-decision-v05-json", default=str(DEFAULT_PARALLEL_DECISION_V05_PATH))
    p.add_argument(
        "--parallel-decision-equilibrium-v06-json",
        default=str(DEFAULT_PARALLEL_DECISION_EQUILIBRIUM_V06_PATH),
    )
    p.add_argument("--parallel-decision-history-jsonl", default=str(DEFAULT_PARALLEL_DECISION_HISTORY_PATH))
    p.add_argument("--convergence-trace-json", default=str(DEFAULT_CONVERGENCE_TRACE_PATH))
    p.add_argument("--convergence-trace-history-jsonl", default=str(DEFAULT_CONVERGENCE_TRACE_HISTORY_PATH))
    p.add_argument("--convergence-anomaly-json", default=str(DEFAULT_CONVERGENCE_ANOMALY_PATH))
    p.add_argument("--convergence-drift-forecast-json", default=str(DEFAULT_CONVERGENCE_DRIFT_FORECAST_PATH))
    p.add_argument("--convergence-drift-history-jsonl", default=str(DEFAULT_CONVERGENCE_DRIFT_HISTORY_PATH))
    p.add_argument("--convergence-self-heal-json", default=str(DEFAULT_CONVERGENCE_SELF_HEAL_PATH))
    p.add_argument("--convergence-self-heal-applied-json", default=str(DEFAULT_CONVERGENCE_SELF_HEAL_APPLIED_PATH))
    p.add_argument("--convergence-self-heal-outcome-json", default=str(DEFAULT_CONVERGENCE_SELF_HEAL_OUTCOME_PATH))
    p.add_argument("--convergence-self-heal-policy-json", default=str(DEFAULT_CONVERGENCE_SELF_HEAL_POLICY_PATH))
    p.add_argument(
        "--convergence-parallel-civilization-insight-json",
        default=str(DEFAULT_CONVERGENCE_PARALLEL_CIV_INSIGHT_PATH),
    )
    p.add_argument(
        "--convergence-parallel-civilization-insight-trend-json",
        default=str(DEFAULT_CONVERGENCE_PARALLEL_CIV_INSIGHT_TREND_PATH),
    )
    p.add_argument(
        "--convergence-parallel-multi-compare-json",
        default=str(DEFAULT_CONVERGENCE_PARALLEL_MULTI_COMPARE_PATH),
    )
    p.add_argument(
        "--convergence-parallel-civilization-gene-json",
        default=str(DEFAULT_CONVERGENCE_PARALLEL_CIV_GENE_PATH),
    )
    p.add_argument(
        "--parallel-outputs-history-jsonl",
        default=str(DEFAULT_PARALLEL_OUTPUTS_HISTORY_PATH),
    )
    p.add_argument("--scheduler-alerts-json", default=str(DEFAULT_SCHEDULER_ALERTS_PATH))
    p.add_argument("--scheduler-alerts-history-jsonl", default=str(DEFAULT_SCHEDULER_ALERTS_HISTORY_PATH))
    p.add_argument("--history-validator-report-json", default=str(DEFAULT_HISTORY_VALIDATOR_REPORT_PATH))
    p.add_argument("--alert-precision-summary-json", default=str(DEFAULT_ALERT_PRECISION_SUMMARY_PATH))
    p.add_argument("--auto-thresholds-json", default=str(DEFAULT_AUTO_THRESHOLDS_PATH))
    p.add_argument("--auto-threshold-report-json", default=str(DEFAULT_AUTO_THRESHOLD_REPORT_PATH))
    p.add_argument(
        "--gene-threshold-json",
        default=str(DEFAULT_GENE_THRESHOLD_PATH),
    )
    p.add_argument("--github-sync-result-json", default=str(DEFAULT_GITHUB_SYNC_RESULT_PATH))
    p.add_argument("--github-sync-history-jsonl", default=str(DEFAULT_GITHUB_SYNC_HISTORY_PATH))
    p.add_argument("--snapshot-store-dir", default=str(DEFAULT_SNAPSHOT_STORE_DIR))
    p.add_argument("--window-days", type=int, default=7)
    p.add_argument("--calendar-days", type=int, default=30)
    p.add_argument("--output-html", default=str(DEFAULT_OUTPUT_HTML))
    args = p.parse_args()
    out = build_scheduler_dashboard(
        status_json=Path(args.status_json),
        heal_json=Path(args.heal_json),
        plan_json=Path(args.plan_json),
        apply_json=Path(args.apply_json),
        history_jsonl=Path(args.history_jsonl),
        mini_trace_jsonl=Path(args.mini_trace_jsonl),
        mini_trace_health_json=Path(args.mini_trace_health_json),
        mini_feedback_json=Path(args.mini_feedback_json),
        evolution_control_json=Path(args.evolution_control_json),
        causal_credit_log_jsonl=Path(args.causal_credit_log_jsonl),
        causal_evolution_log_jsonl=Path(args.causal_evolution_log_jsonl),
        parallel_decision_v02_json=Path(args.parallel_decision_v02_json),
        parallel_decision_v03_json=Path(args.parallel_decision_v03_json),
        parallel_decision_v05_json=Path(args.parallel_decision_v05_json),
        parallel_decision_equilibrium_v06_json=Path(args.parallel_decision_equilibrium_v06_json),
        parallel_decision_history_jsonl=Path(args.parallel_decision_history_jsonl),
        convergence_trace_json=Path(args.convergence_trace_json),
        convergence_trace_history_jsonl=Path(args.convergence_trace_history_jsonl),
        convergence_anomaly_json=Path(args.convergence_anomaly_json),
        convergence_drift_forecast_json=Path(args.convergence_drift_forecast_json),
        convergence_drift_history_jsonl=Path(args.convergence_drift_history_jsonl),
        convergence_self_heal_json=Path(args.convergence_self_heal_json),
        convergence_self_heal_applied_json=Path(args.convergence_self_heal_applied_json),
        convergence_self_heal_outcome_json=Path(args.convergence_self_heal_outcome_json),
        convergence_self_heal_policy_json=Path(args.convergence_self_heal_policy_json),
        convergence_parallel_civilization_insight_json=Path(args.convergence_parallel_civilization_insight_json),
        convergence_parallel_civilization_insight_trend_json=Path(
            args.convergence_parallel_civilization_insight_trend_json
        ),
        convergence_parallel_multi_compare_json=Path(args.convergence_parallel_multi_compare_json),
        convergence_parallel_civilization_gene_json=Path(args.convergence_parallel_civilization_gene_json),
        parallel_outputs_history_jsonl=Path(args.parallel_outputs_history_jsonl),
        scheduler_alerts_json=Path(args.scheduler_alerts_json),
        scheduler_alerts_history_jsonl=Path(args.scheduler_alerts_history_jsonl),
        history_validator_report_json=Path(args.history_validator_report_json),
        alert_precision_summary_json=Path(args.alert_precision_summary_json),
        auto_thresholds_json=Path(args.auto_thresholds_json),
        auto_threshold_report_json=Path(args.auto_threshold_report_json),
        gene_threshold_json=Path(args.gene_threshold_json),
        github_sync_result_json=Path(args.github_sync_result_json),
        github_sync_history_jsonl=Path(args.github_sync_history_jsonl),
        snapshot_store_dir=Path(args.snapshot_store_dir),
        window_days=int(args.window_days),
        calendar_days=int(args.calendar_days),
        output_html=Path(args.output_html),
    )
    print(f"scheduler_dashboard={out}")


if __name__ == "__main__":
    main()
