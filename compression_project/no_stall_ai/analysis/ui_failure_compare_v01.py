from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List


def _ensure_dict(value: Any) -> Dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}


def _ensure_list(value: Any) -> List[Any]:
    return list(value) if isinstance(value, list) else []


def _safe_str(value: Any) -> str:
    return "" if value is None else str(value)


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except Exception:
        return default


def _safe_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _normalize_token(value: Any) -> str:
    return _safe_str(value).strip().lower()


def _list_changed(before: List[Any], after: List[Any]) -> bool:
    return sorted(_safe_str(x) for x in before) != sorted(_safe_str(x) for x in after)


def _contains_token(values: List[str], token: str) -> bool:
    token = _normalize_token(token)
    return any(token in _normalize_token(value) for value in values)


def _semantic_identity_drift_from_traces(traces: List[Dict[str, Any]], last_success_mode: str) -> bool:
    if "inline_confirm" not in _normalize_token(last_success_mode):
        return False
    for trace in traces:
        item = _ensure_dict(trace)
        before = _normalize_token(_ensure_dict(item.get("planner_state_signature")).get("before"))
        after = _normalize_token(_ensure_dict(item.get("planner_state_signature")).get("after"))
        events = {_normalize_token(x) for x in _ensure_list(item.get("timeline_events"))}
        post_save_replan = _ensure_dict(item.get("post_save_replan"))
        replan_reason = _normalize_token(post_save_replan.get("reason"))
        if _safe_bool(post_save_replan.get("enabled")) and (
            "relabel" in replan_reason or "confirm" in replan_reason
        ):
            return True
        if "post_save_replan" in events and "save_before_confirm" in before and "preconfirm" in after:
            return True
    return False


def _delayed_subtree_from_traces(traces: List[Dict[str, Any]]) -> bool:
    for trace in traces:
        item = _ensure_dict(trace)
        events = {_normalize_token(x) for x in _ensure_list(item.get("timeline_events"))}
        before_signals = _ensure_dict(item.get("ui_signals_before"))
        after_signals = _ensure_dict(item.get("ui_signals_after"))
        before_status = _normalize_token(before_signals.get("status_text"))
        after_status = _normalize_token(after_signals.get("status_text"))
        if "subtree_appeared" in events or "generalized_subtree_wait" in events:
            return True
        if "waiting for settings subtree" in before_status or "waiting for settings subtree" in after_status:
            return True
    return False


def _semantic_wait_flag_from_traces(traces: List[Dict[str, Any]]) -> bool:
    for trace in traces:
        item = _ensure_dict(trace)
        before_signals = _ensure_dict(item.get("ui_signals_before"))
        after_signals = _ensure_dict(item.get("ui_signals_after"))
        before_status = _normalize_token(before_signals.get("status_text"))
        after_status = _normalize_token(after_signals.get("status_text"))
        delta_dom = _ensure_dict(item.get("delta_dom"))
        if _safe_bool(delta_dom.get("save_settings_enabled_changed")):
            return True
        if any(
            token in before_status or token in after_status
            for token in (
                "loading",
                "enable shortly",
                "save is enabled",
                "save is available",
                "language change accepted",
            )
        ):
            return True
    return False


def _semantic_wait_components_from_traces(traces: List[Dict[str, Any]]) -> Dict[str, bool]:
    state = False
    content = False
    subtree = False

    for trace in traces:
        item = _ensure_dict(trace)
        before_signals = _ensure_dict(item.get("ui_signals_before"))
        after_signals = _ensure_dict(item.get("ui_signals_after"))
        before_status = _normalize_token(before_signals.get("status_text"))
        after_status = _normalize_token(after_signals.get("status_text"))
        delta_dom = _ensure_dict(item.get("delta_dom"))
        events = {_normalize_token(x) for x in _ensure_list(item.get("timeline_events"))}

        if _safe_bool(delta_dom.get("save_settings_enabled_changed")) or any(
            token in before_status or token in after_status
            for token in (
                "enable shortly",
                "save is enabled",
                "save is available",
                "changes not applied",
            )
        ):
            state = True

        if _safe_bool(delta_dom.get("language_select_visible_changed")) or any(
            token in before_status or token in after_status
            for token in (
                "language pack is loading",
                "translation",
                "language changed",
                "language change accepted",
            )
        ):
            content = True

        if "generalized_subtree_wait" in events or "subtree_appeared" in events or any(
            token in before_status or token in after_status
            for token in (
                "waiting for settings subtree",
                "iframe",
            )
        ):
            subtree = True

    return {
        "semantic_wait_flag_state": state,
        "semantic_wait_flag_content": content,
        "semantic_wait_flag_subtree": subtree,
        "semantic_wait_flag": state or content or subtree,
    }


def _iter_input_files(input_paths: Iterable[str]) -> List[Path]:
    files: List[Path] = []
    for raw in input_paths:
        path = Path(raw)
        if any(ch in raw for ch in "*?[]"):
            files.extend(sorted(Path().glob(raw)))
        elif path.is_dir():
            files.extend(sorted(path.rglob("*.json")))
        elif path.is_file():
            files.append(path)
    unique: Dict[str, Path] = {}
    for path in files:
        unique[str(path.resolve())] = path
    return list(unique.values())


def _derive_scenario_name(payload: Dict[str, Any], path: Path) -> str:
    final_state = _ensure_dict(payload.get("final_state"))
    url = _safe_str(final_state.get("url"))
    if url:
        name = Path(url.split("?")[0]).name
        if name:
            return name
    return path.stem


def _failure_axis_signals(
    *,
    timeline_event_counts: Dict[str, Any],
    delta_dom_true_counts: Dict[str, Any],
    final_state: Dict[str, Any],
    initial_missing_nodes: List[str],
    final_missing_nodes: List[str],
    traces: List[Dict[str, Any]],
    last_success_mode: str,
) -> Dict[str, bool]:
    elements = _ensure_list(final_state.get("elements"))
    duplicate_mode = False
    duplicate_counter: Counter[str] = Counter()
    save_like_enabled = 0
    tab_like_enabled = 0
    select_like_enabled = 0
    for raw in elements:
        item = _ensure_dict(raw)
        if not _safe_bool(item.get("visible", True)) or not _safe_bool(item.get("enabled", True)):
            continue
        text = _normalize_token(item.get("text"))
        aria = _normalize_token(item.get("aria_label"))
        node_id = _normalize_token(item.get("id"))
        tag = _normalize_token(item.get("tag_name") or item.get("type"))
        key = f"{tag}|{text}|{aria}"
        duplicate_counter[key] += 1
        if duplicate_counter[key] >= 2 and (text or aria):
            duplicate_mode = True
        blob = " ".join(x for x in (text, aria, node_id) if x)
        if any(token in blob for token in ("save", "apply", "confirm save")):
            save_like_enabled += 1
        if "tab" in tag or "tab" in blob:
            tab_like_enabled += 1
        if tag in {"select", "combobox"} or any(token in blob for token in ("select", "language")):
            select_like_enabled += 1

    ambiguity = (
        save_like_enabled >= 2
        or tab_like_enabled >= 2
        or select_like_enabled >= 2
        or any(
            token in _ensure_dict(timeline_event_counts)
            for token in ("duplicate", "candidate_conflict", "duplicate_mode")
        )
    )
    identity_drift = (
        _ensure_dict(delta_dom_true_counts).get("label_changed", 0) > 0
        or _ensure_dict(delta_dom_true_counts).get("id_swapped", 0) > 0
        or _semantic_identity_drift_from_traces(traces, last_success_mode)
    )
    delayed_subtree = (
        _ensure_dict(timeline_event_counts).get("subtree_appeared", 0) > 0
        or _ensure_dict(timeline_event_counts).get("generalized_subtree_wait", 0) > 0
        or _delayed_subtree_from_traces(traces)
        or (
            len(initial_missing_nodes) > 0
            and len(final_missing_nodes) < len(initial_missing_nodes)
        )
    )
    return {
        "ambiguity": bool(ambiguity),
        "identity_drift": bool(identity_drift),
        "delayed_subtree": bool(delayed_subtree),
    }


def _failure_phase(axis_signals: Dict[str, bool], step_count: int) -> str:
    if bool(axis_signals.get("delayed_subtree", False)):
        return "post-wait"
    if bool(axis_signals.get("identity_drift", False)):
        return "post-relabel"
    if bool(axis_signals.get("ambiguity", False)):
        return "pre-step" if int(step_count) <= 2 else "save-phase"
    return "unknown"


def _final_visible_nodes(final_state: Dict[str, Any]) -> List[str]:
    visible: List[str] = []
    for raw in _ensure_list(final_state.get("elements")):
        item = _ensure_dict(raw)
        if not _safe_bool(item.get("visible", True)):
            continue
        node_id = _safe_str(item.get("id"))
        if node_id:
            visible.append(node_id)
    return visible


def _summarize_trace(payload: Dict[str, Any], path: Path) -> Dict[str, Any]:
    plan_state = _ensure_dict(payload.get("plan_state"))
    traces = _ensure_list(payload.get("traces"))
    final_state = _ensure_dict(payload.get("final_state"))
    runtime = _ensure_dict(final_state.get("runtime"))
    first_trace = _ensure_dict(traces[0] if traces else {})
    initial_observation_quality = _ensure_dict(first_trace.get("executor_observation_quality_before"))
    initial_missing_nodes = _ensure_list(initial_observation_quality.get("missing_tracked_nodes"))
    final_missing_nodes = _ensure_list(_ensure_dict(runtime.get("observation_quality")).get("missing_tracked_nodes"))

    event_counter: Counter[str] = Counter()
    planner_before: List[str] = []
    planner_after: List[str] = []
    appeared_counter: Counter[str] = Counter()
    disappeared_counter: Counter[str] = Counter()
    delta_true_counter: Counter[str] = Counter()
    progress_before: List[float] = []
    progress_after: List[float] = []

    for trace in traces:
        item = _ensure_dict(trace)
        event_counter.update(_ensure_list(item.get("timeline_events")))
        planner_sig = _ensure_dict(item.get("planner_state_signature"))
        planner_before.append(_safe_str(planner_sig.get("before")))
        planner_after.append(_safe_str(planner_sig.get("after")))

        delta_dom = _ensure_dict(item.get("delta_dom"))
        for key, value in delta_dom.items():
            if key in {"appeared_nodes", "disappeared_nodes"}:
                continue
            if bool(value):
                delta_true_counter[key] += 1
        appeared_counter.update(_ensure_list(delta_dom.get("appeared_nodes")))
        disappeared_counter.update(_ensure_list(delta_dom.get("disappeared_nodes")))

        progress_before.append(_safe_float(_ensure_dict(item.get("ui_progress_vector_before")).get("tracked_exists_ratio")))
        progress_after.append(_safe_float(_ensure_dict(item.get("ui_progress_vector_after")).get("tracked_exists_ratio")))

    row = {
        "path": str(path),
        "scenario": _derive_scenario_name(payload, path),
        "status": _safe_str(plan_state.get("status")),
        "last_success_mode": _safe_str(plan_state.get("last_success_mode")),
        "step_count": int(_safe_float(plan_state.get("step_count", 0), 0)),
        "trace_count": len(traces),
        "active_tab_final": _safe_str(runtime.get("active_tab")),
        "status_text_final": _safe_str(runtime.get("status_text")),
        "missing_tracked_nodes_initial": initial_missing_nodes,
        "missing_tracked_nodes_final": final_missing_nodes,
        "executor_observation_quality_before": initial_observation_quality,
        "executor_observation_quality_after": _ensure_dict(runtime.get("observation_quality")),
        "timeline_event_counts": dict(event_counter),
        "planner_state_before_sequence": [x for x in planner_before if x],
        "planner_state_after_sequence": [x for x in planner_after if x],
        "delta_dom_true_counts": dict(delta_true_counter),
        "appeared_nodes_counts": dict(appeared_counter),
        "disappeared_nodes_counts": dict(disappeared_counter),
        "progress_exists_ratio_before_max": max(progress_before) if progress_before else 0.0,
        "progress_exists_ratio_after_max": max(progress_after) if progress_after else 0.0,
    }
    axis_signals = _failure_axis_signals(
        timeline_event_counts=row["timeline_event_counts"],
        delta_dom_true_counts=row["delta_dom_true_counts"],
        final_state=final_state,
        initial_missing_nodes=initial_missing_nodes,
        final_missing_nodes=final_missing_nodes,
        traces=[_ensure_dict(x) for x in traces],
        last_success_mode=row["last_success_mode"],
    )
    row["failure_axis_signals"] = axis_signals
    row["failure_phase"] = _failure_phase(axis_signals, row["step_count"])
    row.update(_semantic_wait_components_from_traces([_ensure_dict(x) for x in traces]))
    row["failure_end_state"] = {
        "final_status_text": row["status_text_final"],
        "final_visible_nodes": _final_visible_nodes(final_state),
        "final_missing_nodes": row["missing_tracked_nodes_final"],
    }
    return row


def _build_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_status: Counter[str] = Counter()
    by_scenario: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"runs": 0, "status_counts": Counter(), "timeline_events": Counter()})
    event_totals: Counter[str] = Counter()
    delta_totals: Counter[str] = Counter()

    for row in rows:
        status = _safe_str(row.get("status"))
        scenario = _safe_str(row.get("scenario"))
        by_status[status] += 1
        by_scenario[scenario]["runs"] += 1
        by_scenario[scenario]["status_counts"][status] += 1
        by_scenario[scenario]["timeline_events"].update(_ensure_dict(row.get("timeline_event_counts")))
        event_totals.update(_ensure_dict(row.get("timeline_event_counts")))
        delta_totals.update(_ensure_dict(row.get("delta_dom_true_counts")))

    scenario_summary: Dict[str, Any] = {}
    for scenario, payload in sorted(by_scenario.items()):
        runs = int(payload["runs"])
        status_counts = dict(payload["status_counts"])
        success_rate = _safe_float(status_counts.get("success", 0), 0.0) / max(1, runs)
        dominant_events = payload["timeline_events"].most_common(5)
        scenario_summary[scenario] = {
            "runs": runs,
            "status_counts": status_counts,
            "success_rate": round(success_rate, 6),
            "dominant_timeline_events": [{"event": event, "count": count} for event, count in dominant_events],
        }

    status_pattern_clusters: Dict[str, List[str]] = defaultdict(list)
    for row in rows:
        before_seq = _ensure_list(row.get("planner_state_before_sequence"))
        after_seq = _ensure_list(row.get("planner_state_after_sequence"))
        signature = " -> ".join((before_seq[:2] + after_seq[-2:])[:4])
        status_pattern_clusters[signature].append(_safe_str(row.get("path")))

    return {
        "version": "ui_failure_compare_v01",
        "input_count": len(rows),
        "status_counts": dict(by_status),
        "timeline_event_totals": dict(event_totals),
        "delta_dom_totals": dict(delta_totals),
        "scenario_summary": scenario_summary,
        "planner_state_clusters": [
            {"signature": sig, "count": len(paths), "sample_paths": paths[:5]}
            for sig, paths in sorted(status_pattern_clusters.items(), key=lambda item: len(item[1]), reverse=True)
            if sig
        ],
    }


def _write_csv(rows: List[Dict[str, Any]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "scenario",
        "status",
        "last_success_mode",
        "step_count",
        "trace_count",
        "active_tab_final",
        "status_text_final",
        "missing_tracked_nodes_initial",
        "missing_tracked_nodes_final",
        "executor_observation_quality_before",
        "executor_observation_quality_after",
        "timeline_event_counts",
        "delta_dom_true_counts",
        "appeared_nodes_counts",
        "disappeared_nodes_counts",
        "planner_state_before_sequence",
        "planner_state_after_sequence",
        "progress_exists_ratio_before_max",
        "progress_exists_ratio_after_max",
        "failure_axis_signals",
        "failure_phase",
        "semantic_wait_flag_state",
        "semantic_wait_flag_content",
        "semantic_wait_flag_subtree",
        "semantic_wait_flag",
        "failure_end_state",
        "path",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "missing_tracked_nodes_initial": json.dumps(row.get("missing_tracked_nodes_initial", []), ensure_ascii=False),
                    "missing_tracked_nodes_final": json.dumps(row.get("missing_tracked_nodes_final", []), ensure_ascii=False),
                    "executor_observation_quality_before": json.dumps(row.get("executor_observation_quality_before", {}), ensure_ascii=False),
                    "executor_observation_quality_after": json.dumps(row.get("executor_observation_quality_after", {}), ensure_ascii=False),
                    "timeline_event_counts": json.dumps(row.get("timeline_event_counts", {}), ensure_ascii=False),
                    "delta_dom_true_counts": json.dumps(row.get("delta_dom_true_counts", {}), ensure_ascii=False),
                    "appeared_nodes_counts": json.dumps(row.get("appeared_nodes_counts", {}), ensure_ascii=False),
                    "disappeared_nodes_counts": json.dumps(row.get("disappeared_nodes_counts", {}), ensure_ascii=False),
                    "planner_state_before_sequence": json.dumps(row.get("planner_state_before_sequence", []), ensure_ascii=False),
                    "planner_state_after_sequence": json.dumps(row.get("planner_state_after_sequence", []), ensure_ascii=False),
                    "failure_axis_signals": json.dumps(row.get("failure_axis_signals", {}), ensure_ascii=False),
                    "semantic_wait_flag": json.dumps(row.get("semantic_wait_flag", False), ensure_ascii=False),
                    "failure_end_state": json.dumps(row.get("failure_end_state", {}), ensure_ascii=False),
                }
            )


def _write_markdown(summary: Dict[str, Any], path: Path) -> None:
    lines = [
        "# UI Failure Compare v01",
        "",
        f"- input_count: {summary.get('input_count', 0)}",
        f"- status_counts: `{json.dumps(summary.get('status_counts', {}), ensure_ascii=False)}`",
        "",
        "## Scenario Summary",
        "",
    ]
    for scenario, item in _ensure_dict(summary.get("scenario_summary")).items():
        lines.append(f"### {scenario}")
        lines.append(f"- runs: {item.get('runs', 0)}")
        lines.append(f"- success_rate: {item.get('success_rate', 0.0)}")
        lines.append(f"- status_counts: `{json.dumps(item.get('status_counts', {}), ensure_ascii=False)}`")
        lines.append(
            f"- dominant_timeline_events: `{json.dumps(item.get('dominant_timeline_events', []), ensure_ascii=False)}`"
        )
        lines.append("")
    lines.extend(
        [
            "## Planner State Clusters",
            "",
        ]
    )
    for cluster in _ensure_list(summary.get("planner_state_clusters"))[:10]:
        lines.append(f"- `{cluster.get('signature', '')}` ({cluster.get('count', 0)})")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare UI Planner trace failures using schema v01 signals.")
    parser.add_argument(
        "--inputs",
        nargs="+",
        required=True,
        help="JSON files, directories, or glob patterns to compare.",
    )
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory to write summary artifacts.",
    )
    args = parser.parse_args()

    files = _iter_input_files(args.inputs)
    rows: List[Dict[str, Any]] = []
    for path in files:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(payload, dict) or "traces" not in payload or "plan_state" not in payload:
            continue
        rows.append(_summarize_trace(payload, path))

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = _build_summary(rows)
    (output_dir / "ui_failure_compare_summary_v01.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_csv(rows, output_dir / "ui_failure_compare_table_v01.csv")
    _write_markdown(summary, output_dir / "ui_failure_compare_report_v01.md")

    print(f"input_count={len(rows)}")
    print(f"summary_json={output_dir / 'ui_failure_compare_summary_v01.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
