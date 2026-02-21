"""Daily health checker for NoStall multi-line research OS."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _count_lines(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as f:
        return sum(1 for _ in f if _.strip())


def _file_age_hours(path: Path) -> float:
    if not path.exists():
        return 99999.0
    mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - mtime).total_seconds() / 3600.0)


def _is_fresh(path: Path, threshold_hours: float = 30.0) -> bool:
    return path.exists() and _file_age_hours(path) <= threshold_hours


def _line_status(ok: bool, reason: str = "") -> Dict[str, Any]:
    return {"ok": bool(ok), "reason": reason}


def _last_row(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    return rows[-1] if rows else {}


def _recent_rows(rows: List[Dict[str, Any]], hours: float = 26.0) -> List[Dict[str, Any]]:
    lower = datetime.now(timezone.utc) - timedelta(hours=hours)
    out: List[Dict[str, Any]] = []
    for row in rows:
        ts = row.get("timestamp") or row.get("generated_utc")
        if not isinstance(ts, str):
            continue
        s = ts[:-1] + "+00:00" if ts.endswith("Z") else ts
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if dt >= lower:
            out.append(row)
    return out


def build_health_snapshot(events_path: Path) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    prev_events = _read_jsonl(events_path)
    prev = _last_row(prev_events)

    paths = {
        "api": Path("no_stall/ab_test/dashboard/api_law_dashboard.html"),
        "math": Path("no_stall/mini_math/dashboard/math_research_dashboard.html"),
        "behavior": Path("no_stall/mini_behavior/dashboard/behavior_dashboard.html"),
        "persona": Path("no_stall/mini_behavior/dashboard/persona_dashboard.html"),
        "correlation": Path("no_stall/research/correlation_dashboard.html"),
        "concept": Path("no_stall/concept_digger/dashboard/concept_digger_dashboard.html"),
        "causal": Path("no_stall/research/causal_adoption_dashboard.html"),
        "hyper": Path("no_stall/research/hyper_dashboard.html"),
        "lifecycle": Path("no_stall/research/law_lifecycle_dashboard.html"),
        "evolution": Path("no_stall/research/evolution_tree_dashboard.html"),
        "lineage_cfg": Path("no_stall/config/driver_lineage_config.json"),
    }

    lines: Dict[str, Dict[str, Any]] = {}
    for key, path in paths.items():
        if key == "lineage_cfg":
            ok = path.exists()
            lines["LineageFactor"] = _line_status(ok, "" if ok else "lineage config missing")
            continue
        ok = _is_fresh(path, threshold_hours=30.0)
        reason = "" if ok else f"missing_or_stale({path})"
        label = {
            "api": "APILaw",
            "math": "MiniMath",
            "behavior": "MiniBehavior",
            "persona": "Persona",
            "correlation": "Correlation",
            "concept": "ConceptDigger",
            "causal": "CausalAdoption",
            "hyper": "HyperLaw",
            "lifecycle": "LawLifecycle",
            "evolution": "EvolutionTree",
        }[key]
        lines[label] = _line_status(ok, reason)

    # 生成量・安定性メトリクス
    mini_math_results = Path("no_stall/mini_math/mini_math_results.jsonl")
    concept_units = Path("no_stall/research/concept_units.jsonl")
    hyper_concepts = Path("no_stall/research/hyper_concepts.jsonl")
    lifecycle_data = _read_json(Path("no_stall/research/law_lifecycle_data.json"))
    causal_rows = _read_jsonl(Path("no_stall/research/causal_adoption_report.jsonl"))
    lineage_cfg = _read_json(paths["lineage_cfg"])
    predictor_summary = _read_json(Path("no_stall/research/evolution_predictor_summary.json"))
    health_events_recent = _recent_rows(prev_events, hours=24.0 * 7.0)

    prev_metrics = prev.get("metrics", {}) if isinstance(prev.get("metrics"), dict) else {}
    mini_math_count = _count_lines(mini_math_results)
    concept_count = _count_lines(concept_units)
    hyper_count = _count_lines(hyper_concepts)

    accepted_recent = sum(1 for r in _recent_rows(causal_rows, 26.0) if bool(r.get("accepted", False)))
    rejected_recent = sum(1 for r in _recent_rows(causal_rows, 26.0) if not bool(r.get("accepted", False)))
    regression_spike = any(_safe_float(r.get("regression_cases"), 0.0) > 0 for r in _recent_rows(causal_rows, 26.0))

    stable_count = int((lifecycle_data.get("state_counts") or {}).get("stable", 0))
    deprecated_count = int((lifecycle_data.get("state_counts") or {}).get("deprecated", 0))
    lineage_factor = _safe_float(lineage_cfg.get("lineage_factor"), 0.0)
    prev_lineage = _safe_float(prev_metrics.get("lineage_factor"), lineage_factor)
    lineage_delta = lineage_factor - prev_lineage

    metrics = {
        "dashboard_fresh_count": sum(1 for k, v in lines.items() if v.get("ok")),
        "dashboard_total": len(lines),
        "mini_math_new_sequences": mini_math_count - int(prev_metrics.get("mini_math_count", mini_math_count)),
        "concept_new_units": concept_count - int(prev_metrics.get("concept_count", concept_count)),
        "hyper_count": hyper_count,
        "hyper_count_delta": hyper_count - int(prev_metrics.get("hyper_count", hyper_count)),
        "accepted_recent": accepted_recent,
        "rejected_recent": rejected_recent,
        "regression_spike": regression_spike,
        "stable_count": stable_count,
        "deprecated_count": deprecated_count,
        "lineage_factor": lineage_factor,
        "lineage_delta": round(lineage_delta, 6),
        "predictor_law_nodes": int((predictor_summary.get("input_counts") or {}).get("law_nodes", 0)),
        "history_7d_events": len(health_events_recent),
        "mini_math_count": mini_math_count,
        "concept_count": concept_count,
    }

    # 総合判定
    fail_count = sum(1 for _, s in lines.items() if not s.get("ok"))
    status = "healthy"
    recommendations: List[str] = []
    if fail_count >= 3:
        status = "degraded"
    elif fail_count > 0 or regression_spike:
        status = "warning"

    if not lines.get("HyperLaw", {}).get("ok"):
        recommendations.append("Check Hyper pipeline output and source logs.")
    if metrics["hyper_count"] <= 0:
        recommendations.append("Hyper concepts are zero. review mix/hyper thresholds.")
    if regression_spike:
        recommendations.append("Regression spike detected. inspect causal adoption and lifecycle thresholds.")
    if abs(metrics["lineage_delta"]) > 0.03:
        recommendations.append("lineage_factor moved sharply. verify tuner report.")
    if not recommendations:
        recommendations.append("No major issue detected. keep monitoring daily trend.")

    overall = {
        "status": status,
        "fail_count": fail_count,
        "recommendation": recommendations,
    }

    snapshot = {
        "timestamp": _iso_now(),
        "status": status,
        "lines": lines,
        "metrics": metrics,
        "overall": overall,
    }
    return snapshot, {"prev_events_count": len(prev_events)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Build NoStall health report from 11-line outputs.")
    parser.add_argument("--output-json", default="no_stall/research/health_report.json")
    parser.add_argument("--output-html", default="no_stall/research/health_report.html")
    parser.add_argument("--events-jsonl", default="no_stall/research/health_events.jsonl")
    args = parser.parse_args()

    events_path = Path(args.events_jsonl)
    snapshot, meta = build_health_snapshot(events_path)

    out_json = Path(args.output_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # lightweight HTML report
    html = f"""<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><title>NoStall Health Report</title>
<style>body{{font-family:Segoe UI,Yu Gothic UI,sans-serif;margin:20px}} .ok{{color:#0a7a2f}} .ng{{color:#b00020}} pre{{background:#f6f8fa;padding:12px;border-radius:8px}}</style>
</head><body>
<h2>NoStall Health Report</h2>
<p>timestamp: {snapshot["timestamp"]}</p>
<p>status: <b>{snapshot["status"]}</b></p>
<h3>Lines</h3>
<pre>{json.dumps(snapshot["lines"], ensure_ascii=False, indent=2)}</pre>
<h3>Metrics</h3>
<pre>{json.dumps(snapshot["metrics"], ensure_ascii=False, indent=2)}</pre>
<h3>Recommendations</h3>
<pre>{json.dumps(snapshot["overall"]["recommendation"], ensure_ascii=False, indent=2)}</pre>
</body></html>"""
    out_html = Path(args.output_html)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")

    events_path.parent.mkdir(parents=True, exist_ok=True)
    with events_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(snapshot, ensure_ascii=False) + "\n")

    print(f"health_json={out_json}")
    print(f"health_html={out_html}")
    print(f"health_events={events_path}")
    print(f"prev_events={meta['prev_events_count']}")


if __name__ == "__main__":
    main()
