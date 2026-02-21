from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

try:
    from no_stall_ai.no_stall.analysis.structure_weight_analysis import (
        extract_metric_record,
        iter_dict_nodes,
        recommended_weights,
        summarize_by_mode,
    )
except ModuleNotFoundError:  # pragma: no cover - direct script execution fallback
    from no_stall.analysis.structure_weight_analysis import (  # type: ignore
        extract_metric_record,
        iter_dict_nodes,
        recommended_weights,
        summarize_by_mode,
    )


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            return datetime.fromtimestamp(float(value), tz=timezone.utc)
        except (TypeError, ValueError, OSError):
            return None
    text = str(value).strip()
    if not text:
        return None
    normalized = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _extract_mode(selected_mode: Any) -> str:
    if isinstance(selected_mode, Mapping):
        mode = selected_mode.get("mode")
        return str(mode or "unknown")
    if selected_mode:
        return str(selected_mode)
    return "unknown"


def _collect_timestamped_records(files: Sequence[Path]) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    for file_path in files:
        if not file_path.exists() or not file_path.is_file():
            continue
        suffix = file_path.suffix.lower()
        if suffix not in {".json", ".jsonl"}:
            continue
        if suffix == ".jsonl":
            lines = file_path.read_text(encoding="utf-8").splitlines()
            for line in lines:
                text = line.strip()
                if not text:
                    continue
                try:
                    node = json.loads(text)
                except json.JSONDecodeError:
                    continue
                records.extend(_extract_records_from_payload(node))
            continue

        try:
            payload = json.loads(file_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        records.extend(_extract_records_from_payload(payload))
    return records


def _extract_records_from_payload(payload: Any) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    fallback_ts = None
    if isinstance(payload, Mapping):
        fallback_ts = payload.get("timestamp")
        ultra = payload.get("ultra_payload")
        if fallback_ts is None and isinstance(ultra, Mapping):
            fallback_ts = ultra.get("timestamp")

    for node in iter_dict_nodes(payload):
        metric = extract_metric_record(node)
        if not metric:
            continue
        ts = node.get("timestamp")
        if ts is None:
            ultra = node.get("ultra_payload")
            if isinstance(ultra, Mapping):
                ts = ultra.get("timestamp")
        if ts is None:
            ts = fallback_ts
        out.append(
            {
                "timestamp": ts,
                "mode": metric.get("mode"),
                "selected_mode": metric.get("selected_mode"),
                "router_selected_mode": node.get("router_selected_mode"),
                "router_default_mode": node.get("router_default_mode"),
                "router_reason": node.get("router_reason"),
                "router_dominant_cause": node.get("router_dominant_cause"),
                "router_confidence": node.get("router_confidence"),
                "avg_sigma": metric.get("avg_sigma"),
                "law_score": metric.get("law_score"),
                "cost": metric.get("cost"),
                "drift_after": metric.get("drift_after"),
                "success": metric.get("success"),
                "failure_cause": metric.get("failure_cause", {}),
                "failure_law_reject_count": metric.get("failure_law_reject_count", 0.0),
                "failure_sigma_drop_avg": metric.get("failure_sigma_drop_avg", 0.0),
                "failure_cost_spike_avg": metric.get("failure_cost_spike_avg", 0.0),
                "failure_mini_bias_ratio": metric.get("failure_mini_bias_ratio", 0.0),
                "failure_structure_mismatch_count": metric.get("failure_structure_mismatch_count", 0.0),
                "failure_dominant_cause": metric.get("failure_dominant_cause", "none"),
            }
        )
    return out


def _bucket_timestamp(ts: datetime, bucket: str) -> str:
    if bucket == "hour":
        return ts.strftime("%Y-%m-%d %H:00")
    return ts.strftime("%Y-%m-%d")


def build_time_series(records: Sequence[Mapping[str, Any]], bucket: str = "day") -> Dict[str, Any]:
    grouped: Dict[str, Dict[str, List[Mapping[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for rec in records:
        mode = str(rec.get("mode") or "unknown")
        ts = _parse_timestamp(rec.get("timestamp"))
        if ts is None:
            continue
        key = _bucket_timestamp(ts, bucket)
        grouped[mode][key].append(rec)

    all_buckets = sorted({b for by_mode in grouped.values() for b in by_mode.keys()})
    per_mode: Dict[str, Dict[str, Any]] = {}
    for mode, by_bucket in grouped.items():
        bucket_rows = []
        for key in all_buckets:
            rows = by_bucket.get(key, [])
            if not rows:
                bucket_rows.append(
                    {
                        "bucket": key,
                        "samples": 0,
                        "success_rate": None,
                        "avg_sigma": None,
                        "avg_law_score": None,
                        "avg_cost": None,
                    }
                )
                continue
            success_vals = [1.0 if bool(r.get("success")) else 0.0 for r in rows if r.get("success") is not None]
            sigma_vals = [float(r["avg_sigma"]) for r in rows if _safe_float(r.get("avg_sigma")) is not None]
            law_vals = [float(r["law_score"]) for r in rows if _safe_float(r.get("law_score")) is not None]
            cost_vals = [float(r["cost"]) for r in rows if _safe_float(r.get("cost")) is not None]
            bucket_rows.append(
                {
                    "bucket": key,
                    "samples": len(rows),
                    "success_rate": (sum(success_vals) / len(success_vals)) if success_vals else None,
                    "avg_sigma": (sum(sigma_vals) / len(sigma_vals)) if sigma_vals else None,
                    "avg_law_score": (sum(law_vals) / len(law_vals)) if law_vals else None,
                    "avg_cost": (sum(cost_vals) / len(cost_vals)) if cost_vals else None,
                }
            )
        per_mode[mode] = {"points": bucket_rows}

    return {"bucket_type": bucket, "buckets": all_buckets, "per_mode": per_mode}


def build_scatter_points(records: Sequence[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    points: List[Dict[str, Any]] = []
    for rec in records:
        cost = _safe_float(rec.get("cost"))
        sigma = _safe_float(rec.get("avg_sigma"))
        law = _safe_float(rec.get("law_score"))
        if cost is None or sigma is None or law is None:
            continue
        points.append(
            {
                "cost": cost,
                "avg_sigma": sigma,
                "law_score": law,
                "mode": str(rec.get("mode") or "unknown"),
                "selected_mode": str(rec.get("selected_mode") or ""),
                "success": bool(rec.get("success")) if rec.get("success") is not None else None,
                "timestamp": rec.get("timestamp"),
            }
        )
    return points


def build_mode_heatmap(records: Sequence[Mapping[str, Any]], bucket: str = "day") -> Dict[str, Any]:
    mode_bucket_counts: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    mode_bucket_success: Dict[str, Dict[str, List[float]]] = defaultdict(lambda: defaultdict(list))
    all_modes = set()
    all_buckets = set()

    for rec in records:
        selected_mode = _extract_mode(rec.get("selected_mode"))
        ts = _parse_timestamp(rec.get("timestamp"))
        if ts is None:
            continue
        b = _bucket_timestamp(ts, bucket)
        mode_bucket_counts[selected_mode][b] += 1
        all_modes.add(selected_mode)
        all_buckets.add(b)
        success = rec.get("success")
        if success is not None:
            mode_bucket_success[selected_mode][b].append(1.0 if bool(success) else 0.0)

    modes = sorted(all_modes)
    buckets = sorted(all_buckets)

    matrix: List[List[int]] = []
    success_matrix: List[List[Optional[float]]] = []
    for mode in modes:
        matrix_row = []
        success_row: List[Optional[float]] = []
        for b in buckets:
            matrix_row.append(mode_bucket_counts[mode].get(b, 0))
            values = mode_bucket_success[mode].get(b, [])
            success_row.append(sum(values) / len(values) if values else None)
        matrix.append(matrix_row)
        success_matrix.append(success_row)

    return {
        "bucket_type": bucket,
        "modes": modes,
        "buckets": buckets,
        "count_matrix": matrix,
        "success_rate_matrix": success_matrix,
    }


def build_failure_attribution(records: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    cause_totals: Dict[str, float] = defaultdict(float)
    mode_cause: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    top_laws: Dict[str, int] = defaultdict(int)
    causes = [
        "law_reject",
        "sigma_drop",
        "cost_spike",
        "mini_bias",
        "structure_mismatch",
    ]

    for rec in records:
        mode = str(rec.get("mode") or "unknown")
        failure_cause = rec.get("failure_cause")
        if not isinstance(failure_cause, Mapping):
            continue
        law_reject_count = float(len(failure_cause.get("law_reject", [])))
        sigma_drop_mag = float(abs(_safe_float(rec.get("failure_sigma_drop_avg")) or 0.0))
        cost_spike_mag = float(max(0.0, _safe_float(rec.get("failure_cost_spike_avg")) or 0.0))
        mini_bias = float(max(0.0, _safe_float(rec.get("failure_mini_bias_ratio")) or 0.0))
        mismatch_count = float(_safe_float(rec.get("failure_structure_mismatch_count")) or 0.0)

        values = {
            "law_reject": law_reject_count,
            "sigma_drop": sigma_drop_mag,
            "cost_spike": cost_spike_mag,
            "mini_bias": mini_bias,
            "structure_mismatch": mismatch_count,
        }
        for cause, v in values.items():
            cause_totals[cause] += v
            mode_cause[mode][cause] += v

        for law_id in failure_cause.get("law_reject", []):
            top_laws[str(law_id)] += 1

    modes = sorted(mode_cause.keys())
    matrix = [[mode_cause[m].get(c, 0.0) for c in causes] for m in modes]
    top_law_items = sorted(top_laws.items(), key=lambda kv: kv[1], reverse=True)[:10]

    return {
        "causes": causes,
        "cause_totals": dict(cause_totals),
        "modes": modes,
        "mode_cause_matrix": matrix,
        "top_failing_laws": [{"law_id": law_id, "count": count} for law_id, count in top_law_items],
    }


def build_router_analytics(records: Sequence[Mapping[str, Any]], bucket: str = "day") -> Dict[str, Any]:
    buckets = sorted(
        {
            _bucket_timestamp(ts, bucket)
            for rec in records
            for ts in [_parse_timestamp(rec.get("timestamp"))]
            if ts is not None
        }
    )
    router_modes = sorted(
        {
            str(rec.get("router_selected_mode") or "")
            for rec in records
            if str(rec.get("router_selected_mode") or "")
        }
    )
    causes = sorted(
        {
            str(rec.get("router_dominant_cause") or "")
            for rec in records
            if str(rec.get("router_dominant_cause") or "")
        }
    )

    mode_bucket: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    cause_bucket: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    conf_bucket: Dict[str, List[float]] = defaultdict(list)
    mode_success: Dict[str, List[float]] = defaultdict(list)

    for rec in records:
        ts = _parse_timestamp(rec.get("timestamp"))
        if ts is None:
            continue
        b = _bucket_timestamp(ts, bucket)
        mode = str(rec.get("router_selected_mode") or "")
        cause = str(rec.get("router_dominant_cause") or "")
        conf = _safe_float(rec.get("router_confidence"))
        success = rec.get("success")

        if mode:
            mode_bucket[mode][b] += 1
            if success is not None:
                mode_success[mode].append(1.0 if bool(success) else 0.0)
        if cause:
            cause_bucket[cause][b] += 1
        if conf is not None:
            conf_bucket[b].append(conf)

    mode_timeline = [[mode_bucket[m].get(b, 0) for b in buckets] for m in router_modes]
    cause_heatmap = [[cause_bucket[c].get(b, 0) for b in buckets] for c in causes]
    confidence_series = [
        {"bucket": b, "avg_confidence": (sum(conf_bucket[b]) / len(conf_bucket[b])) if conf_bucket[b] else None}
        for b in buckets
    ]
    mode_success_rate = {
        m: (sum(vals) / len(vals)) if vals else None for m, vals in mode_success.items()
    }

    return {
        "bucket_type": bucket,
        "buckets": buckets,
        "router_modes": router_modes,
        "mode_timeline_matrix": mode_timeline,
        "causes": causes,
        "cause_heatmap_matrix": cause_heatmap,
        "confidence_series": confidence_series,
        "mode_success_rate": mode_success_rate,
    }


def load_current_mode_weights(config_path: Path) -> Dict[str, Dict[str, float]]:
    if not config_path.exists():
        return {}
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    modes = payload.get("modes") if isinstance(payload, Mapping) else None
    if not isinstance(modes, Mapping):
        return {}

    out: Dict[str, Dict[str, float]] = {}
    for mode, weights in modes.items():
        if not isinstance(weights, Mapping):
            continue
        cost = _safe_float(weights.get("cost"))
        sigma = _safe_float(weights.get("sigma"))
        law = _safe_float(weights.get("law"))
        if cost is None or sigma is None or law is None:
            continue
        out[str(mode)] = {"cost": cost, "sigma": sigma, "law": law}
    return out


def build_weight_comparison(
    current: Mapping[str, Mapping[str, float]],
    recommended: Mapping[str, Mapping[str, float]],
) -> Dict[str, Dict[str, Dict[str, Optional[float]]]]:
    result: Dict[str, Dict[str, Dict[str, Optional[float]]]] = {}
    modes = sorted(set(current.keys()) | set(recommended.keys()))
    for mode in modes:
        cur = current.get(mode, {})
        rec = recommended.get(mode, {})
        result[mode] = {
            "current": {
                "cost": _safe_float(cur.get("cost")),
                "sigma": _safe_float(cur.get("sigma")),
                "law": _safe_float(cur.get("law")),
            },
            "recommended": {
                "cost": _safe_float(rec.get("cost")),
                "sigma": _safe_float(rec.get("sigma")),
                "law": _safe_float(rec.get("law")),
            },
            "delta": {
                "cost": _delta(_safe_float(rec.get("cost")), _safe_float(cur.get("cost"))),
                "sigma": _delta(_safe_float(rec.get("sigma")), _safe_float(cur.get("sigma"))),
                "law": _delta(_safe_float(rec.get("law")), _safe_float(cur.get("law"))),
            },
        }
    return result


def _delta(new: Optional[float], old: Optional[float]) -> Optional[float]:
    if new is None or old is None:
        return None
    return new - old


def render_html(payload: Mapping[str, Any]) -> str:
    data_json = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang=\"ja\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>Structure Strategy Dashboard</title>
  <style>
    :root {{
      --bg: #f4f7fb;
      --card: #ffffff;
      --line: #d8e1ee;
      --ink: #172033;
      --muted: #64748b;
      --accent: #1b6ca8;
      --ok: #0f766e;
      --warn: #b45309;
    }}
    body {{
      margin: 0;
      font-family: "Segoe UI", "Yu Gothic UI", sans-serif;
      background: radial-gradient(1200px 600px at 15% -20%, #dbeafe 0%, transparent 60%), var(--bg);
      color: var(--ink);
    }}
    .wrap {{ max-width: 1400px; margin: 20px auto; padding: 0 16px 24px; }}
    .title {{ margin-bottom: 8px; }}
    .meta {{ color: var(--muted); font-size: 12px; }}
    .grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 14px; }}
    .card {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 12px; }}
    .metric {{ font-size: 24px; font-weight: 700; }}
    .section {{ margin-top: 14px; }}
    h1,h2,h3 {{ margin: 0 0 8px; }}
    .charts-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }}
    .chart-box {{ background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 8px; }}
    svg {{ width: 100%; height: 280px; display: block; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid var(--line); padding: 6px 8px; font-size: 12px; text-align: left; }}
    th {{ background: #f8fafc; position: sticky; top: 0; }}
    .table-wrap {{ max-height: 320px; overflow: auto; border: 1px solid var(--line); border-radius: 10px; }}
    .pill {{ display: inline-block; border-radius: 999px; padding: 2px 8px; font-size: 11px; }}
    .ok {{ background: #ccfbf1; color: #115e59; }}
    .warn {{ background: #ffedd5; color: #9a3412; }}
    .legend {{ color: var(--muted); font-size: 12px; margin-top: 4px; }}
  </style>
</head>
<body>
  <div class=\"wrap\">
    <div class=\"title\">
      <h1>Structure Strategy Dashboard</h1>
      <div class=\"meta\">generated_utc=<span id=\"generated\"></span> | source_records=<span id=\"recordCount\"></span></div>
    </div>

    <div class=\"grid\" id=\"summaryGrid\"></div>

    <div class=\"section\">
      <h2>Mode Trend Charts</h2>
      <div class=\"charts-grid\">
        <div class=\"chart-box\"><h3>success_rate(t)</h3><svg id=\"chartSuccess\"></svg></div>
        <div class=\"chart-box\"><h3>avg_sigma(t)</h3><svg id=\"chartSigma\"></svg></div>
        <div class=\"chart-box\"><h3>avg_law_score(t)</h3><svg id=\"chartLaw\"></svg></div>
        <div class=\"chart-box\"><h3>avg_cost(t)</h3><svg id=\"chartCost\"></svg></div>
      </div>
    </div>

    <div class=\"section charts-grid\">
      <div class=\"chart-box\">
        <h2>Scatter: cost vs avg_sigma (color=law_score)</h2>
        <svg id=\"scatter\"></svg>
        <div class=\"legend\">点数: <span id=\"scatterCount\"></span></div>
      </div>
      <div class=\"chart-box\">
        <h2>Selected Mode Heatmap</h2>
        <div class=\"table-wrap\"><table id=\"heatmapTable\"></table></div>
      </div>
    </div>

    <div class=\"section chart-box\">
      <h2>Recommended Weights vs Current</h2>
      <div class=\"table-wrap\"><table id=\"weightsTable\"></table></div>
    </div>

    <div class=\"section chart-box\">
      <h2>Raw Mode Stats</h2>
      <div class=\"table-wrap\"><table id=\"rawStatsTable\"></table></div>
    </div>

    <div class=\"section charts-grid\">
      <div class=\"chart-box\">
        <h2>Failure Attribution Breakdown</h2>
        <div class=\"table-wrap\"><table id=\"failureBreakdownTable\"></table></div>
      </div>
      <div class=\"chart-box\">
        <h2>Failure Cause x Mode Matrix</h2>
        <div class=\"table-wrap\"><table id=\"failureModeMatrixTable\"></table></div>
      </div>
    </div>

    <div class=\"section chart-box\">
      <h2>Top Failing Laws</h2>
      <div class=\"table-wrap\"><table id=\"topFailingLawsTable\"></table></div>
    </div>

    <div class=\"section charts-grid\">
      <div class=\"chart-box\">
        <h2>Structure Router: Mode Timeline</h2>
        <div class=\"table-wrap\"><table id=\"routerModeTimelineTable\"></table></div>
      </div>
      <div class=\"chart-box\">
        <h2>Structure Router: Dominant Cause Heatmap</h2>
        <div class=\"table-wrap\"><table id=\"routerCauseHeatmapTable\"></table></div>
      </div>
    </div>

    <div class=\"section charts-grid\">
      <div class=\"chart-box\">
        <h2>Structure Router: Confidence</h2>
        <div class=\"table-wrap\"><table id=\"routerConfidenceTable\"></table></div>
      </div>
      <div class=\"chart-box\">
        <h2>Structure Router: Mode Success Rate</h2>
        <div class=\"table-wrap\"><table id=\"routerSuccessRateTable\"></table></div>
      </div>
    </div>
  </div>

  <script>
    const payload = {data_json};

    const colors = ["#1d4ed8", "#0f766e", "#b45309", "#9333ea", "#be123c", "#0369a1", "#4d7c0f"];

    const fmt = (v) => (v === null || v === undefined || Number.isNaN(v)) ? "n/a" : Number(v).toFixed(4);

    function summaryCards() {{
      const summary = payload.summary_by_mode || {{}};
      const records = payload.record_count || 0;
      document.getElementById("generated").textContent = payload.generated_utc || "";
      document.getElementById("recordCount").textContent = String(records);
      const el = document.getElementById("summaryGrid");
      const modes = Object.keys(summary);
      if (!modes.length) {{
        el.innerHTML = '<div class="card">データがありません。`structure_metrics_*.jsonl` を蓄積して再生成してください。</div>';
        return;
      }}
      el.innerHTML = modes.map((mode) => {{
        const row = summary[mode] || {{}};
        return `
          <div class="card">
            <h3>${{mode}}</h3>
            <div class="metric">${{fmt(row.success_rate)}}</div>
            <div class="meta">success_rate</div>
            <div class="meta">samples=${{row.samples || 0}} | sigma=${{fmt(row.avg_sigma)}} | law=${{fmt(row.avg_law_score)}}</div>
          </div>
        `;
      }}).join("");
    }}

    function drawLineChart(svgId, metric) {{
      const svg = document.getElementById(svgId);
      const width = 600;
      const height = 280;
      svg.setAttribute("viewBox", `0 0 ${{width}} ${{height}}`);
      const series = (payload.time_series && payload.time_series.per_mode) || {{}};
      const buckets = (payload.time_series && payload.time_series.buckets) || [];
      const modes = Object.keys(series);
      if (!modes.length || !buckets.length) {{
        svg.innerHTML = '<text x="10" y="30" fill="#64748b">データなし</text>';
        return;
      }}

      const values = [];
      for (const mode of modes) {{
        for (const p of (series[mode].points || [])) {{
          const v = p[metric];
          if (v !== null && v !== undefined) values.push(Number(v));
        }}
      }}
      if (!values.length) {{
        svg.innerHTML = '<text x="10" y="30" fill="#64748b">有効な値がありません</text>';
        return;
      }}
      let min = Math.min(...values);
      let max = Math.max(...values);
      if (Math.abs(max - min) < 1e-9) {{ max += 1; min -= 1; }}

      const padding = {{ left: 42, right: 8, top: 12, bottom: 30 }};
      const plotW = width - padding.left - padding.right;
      const plotH = height - padding.top - padding.bottom;
      const xOf = (idx) => padding.left + (idx / Math.max(1, buckets.length - 1)) * plotW;
      const yOf = (v) => padding.top + (1 - ((v - min) / (max - min))) * plotH;

      const grid = [0, 0.25, 0.5, 0.75, 1].map((r) => {{
        const y = padding.top + r * plotH;
        return `<line x1="${{padding.left}}" y1="${{y}}" x2="${{padding.left+plotW}}" y2="${{y}}" stroke="#e2e8f0"/>`;
      }}).join("");
      const axis = `<line x1="${{padding.left}}" y1="${{padding.top+plotH}}" x2="${{padding.left+plotW}}" y2="${{padding.top+plotH}}" stroke="#94a3b8"/>` +
        `<line x1="${{padding.left}}" y1="${{padding.top}}" x2="${{padding.left}}" y2="${{padding.top+plotH}}" stroke="#94a3b8"/>`;

      const lines = modes.map((mode, idx) => {{
        const pts = (series[mode].points || []).map((p, i) => {{
          const v = p[metric];
          return (v === null || v === undefined) ? null : `${{xOf(i)}},${{yOf(Number(v))}}`;
        }}).filter(Boolean);
        if (!pts.length) return "";
        return `<polyline fill="none" stroke="${{colors[idx % colors.length]}}" stroke-width="2" points="${{pts.join(" ")}}"/>`;
      }}).join("");

      const labels = modes.map((mode, idx) => `<text x="${{padding.left + 8 + idx * 90}}" y="${{height - 8}}" fill="${{colors[idx % colors.length]}}" font-size="11">${{mode}}</text>`).join("");
      svg.innerHTML = grid + axis + lines + labels;
    }}

    function drawScatter() {{
      const svg = document.getElementById("scatter");
      const points = payload.scatter_points || [];
      document.getElementById("scatterCount").textContent = String(points.length);
      const width = 600;
      const height = 280;
      svg.setAttribute("viewBox", `0 0 ${{width}} ${{height}}`);
      if (!points.length) {{
        svg.innerHTML = '<text x="10" y="30" fill="#64748b">データなし</text>';
        return;
      }}

      const costs = points.map(p => Number(p.cost));
      const sigmas = points.map(p => Number(p.avg_sigma));
      const laws = points.map(p => Number(p.law_score));
      let minCost = Math.min(...costs), maxCost = Math.max(...costs);
      let minSigma = Math.min(...sigmas), maxSigma = Math.max(...sigmas);
      let minLaw = Math.min(...laws), maxLaw = Math.max(...laws);
      if (Math.abs(maxCost - minCost) < 1e-9) {{ maxCost += 1; minCost -= 1; }}
      if (Math.abs(maxSigma - minSigma) < 1e-9) {{ maxSigma += 1; minSigma -= 1; }}
      if (Math.abs(maxLaw - minLaw) < 1e-9) {{ maxLaw += 1; minLaw -= 1; }}

      const padding = {{ left: 44, right: 10, top: 10, bottom: 28 }};
      const plotW = width - padding.left - padding.right;
      const plotH = height - padding.top - padding.bottom;
      const xOf = (v) => padding.left + ((v - minCost) / (maxCost - minCost)) * plotW;
      const yOf = (v) => padding.top + (1 - ((v - minSigma) / (maxSigma - minSigma))) * plotH;

      const axis = `<line x1="${{padding.left}}" y1="${{padding.top+plotH}}" x2="${{padding.left+plotW}}" y2="${{padding.top+plotH}}" stroke="#94a3b8"/>` +
        `<line x1="${{padding.left}}" y1="${{padding.top}}" x2="${{padding.left}}" y2="${{padding.top+plotH}}" stroke="#94a3b8"/>`;

      const circles = points.map((p) => {{
        const law = Number(p.law_score);
        const ratio = (law - minLaw) / (maxLaw - minLaw);
        const hue = 210 - ratio * 140;
        const fill = `hsl(${{hue}}, 75%, 48%)`;
        return `<circle cx="${{xOf(Number(p.cost))}}" cy="${{yOf(Number(p.avg_sigma))}}" r="4" fill="${{fill}}" opacity="0.8"><title>mode=${{p.mode}} cost=${{fmt(p.cost)}} sigma=${{fmt(p.avg_sigma)}} law=${{fmt(p.law_score)}}</title></circle>`;
      }}).join("");

      svg.innerHTML = axis + circles;
    }}

    function renderHeatmap() {{
      const table = document.getElementById("heatmapTable");
      const hm = payload.heatmap || {{}};
      const buckets = hm.buckets || [];
      const modes = hm.modes || [];
      const matrix = hm.count_matrix || [];
      if (!modes.length || !buckets.length) {{
        table.innerHTML = "<tr><td>データなし</td></tr>";
        return;
      }}
      let maxVal = 0;
      matrix.forEach((r) => r.forEach((v) => {{ if (v > maxVal) maxVal = v; }}));
      const head = `<thead><tr><th>selected_mode</th>${{buckets.map((b) => `<th>${{b}}</th>`).join("")}}</tr></thead>`;
      const bodyRows = modes.map((mode, i) => {{
        const cells = matrix[i].map((v) => {{
          const ratio = maxVal > 0 ? (v / maxVal) : 0;
          const alpha = 0.08 + ratio * 0.6;
          return `<td style=\"background: rgba(27,108,168,${{alpha}});\">${{v}}</td>`;
        }}).join("");
        return `<tr><td>${{mode}}</td>${{cells}}</tr>`;
      }}).join("");
      table.innerHTML = head + `<tbody>${{bodyRows}}</tbody>`;
    }}

    function renderWeights() {{
      const table = document.getElementById("weightsTable");
      const w = payload.weight_comparison || {{}};
      const modes = Object.keys(w);
      if (!modes.length) {{
        table.innerHTML = "<tr><td>重み比較データなし</td></tr>";
        return;
      }}
      const head = "<thead><tr><th>mode</th><th>current(cost/sigma/law)</th><th>recommended</th><th>delta</th></tr></thead>";
      const rows = modes.map((mode) => {{
        const row = w[mode] || {{}};
        const cur = row.current || {{}};
        const rec = row.recommended || {{}};
        const d = row.delta || {{}};
        const deltaClass = (d.sigma || 0) >= 0 ? "ok" : "warn";
        return `<tr>
          <td>${{mode}}</td>
          <td>${{fmt(cur.cost)}} / ${{fmt(cur.sigma)}} / ${{fmt(cur.law)}}</td>
          <td>${{fmt(rec.cost)}} / ${{fmt(rec.sigma)}} / ${{fmt(rec.law)}}</td>
          <td><span class=\"pill ${{deltaClass}}\">${{fmt(d.cost)}} / ${{fmt(d.sigma)}} / ${{fmt(d.law)}}</span></td>
        </tr>`;
      }}).join("");
      table.innerHTML = head + `<tbody>${{rows}}</tbody>`;
    }}

    function renderRawStats() {{
      const table = document.getElementById("rawStatsTable");
      const s = payload.summary_by_mode || {{}};
      const modes = Object.keys(s);
      if (!modes.length) {{
        table.innerHTML = "<tr><td>統計データなし</td></tr>";
        return;
      }}
      const head = "<thead><tr><th>mode</th><th>samples</th><th>success_rate</th><th>avg_sigma</th><th>avg_law</th><th>avg_cost</th><th>avg_drift_after</th></tr></thead>";
      const rows = modes.map((mode) => {{
        const row = s[mode] || {{}};
        return `<tr>
          <td>${{mode}}</td>
          <td>${{row.samples || 0}}</td>
          <td>${{fmt(row.success_rate)}}</td>
          <td>${{fmt(row.avg_sigma)}}</td>
          <td>${{fmt(row.avg_law_score)}}</td>
          <td>${{fmt(row.avg_cost)}}</td>
          <td>${{fmt(row.avg_drift_after)}}</td>
        </tr>`;
      }}).join("");
      table.innerHTML = head + `<tbody>${{rows}}</tbody>`;
    }}

    function renderFailureAttribution() {{
      const fa = payload.failure_attribution || {{}};
      const causes = fa.causes || [];
      const totals = fa.cause_totals || {{}};
      const breakdown = document.getElementById("failureBreakdownTable");
      const modeMatrix = document.getElementById("failureModeMatrixTable");
      const topLaws = document.getElementById("topFailingLawsTable");

      if (!causes.length) {{
        breakdown.innerHTML = "<tr><td>失敗要因データなし</td></tr>";
        modeMatrix.innerHTML = "<tr><td>失敗要因データなし</td></tr>";
        topLaws.innerHTML = "<tr><td>失敗要因データなし</td></tr>";
        return;
      }}

      const totalSum = causes.reduce((acc, c) => acc + Number(totals[c] || 0), 0);
      const bHead = "<thead><tr><th>cause</th><th>score</th><th>ratio</th></tr></thead>";
      const bRows = causes.map((c) => {{
        const v = Number(totals[c] || 0);
        const ratio = totalSum > 0 ? (v / totalSum) : 0;
        return `<tr><td>${{c}}</td><td>${{fmt(v)}}</td><td>${{fmt(ratio)}}</td></tr>`;
      }}).join("");
      breakdown.innerHTML = bHead + `<tbody>${{bRows}}</tbody>`;

      const modes = fa.modes || [];
      const matrix = fa.mode_cause_matrix || [];
      if (!modes.length) {{
        modeMatrix.innerHTML = "<tr><td>mode別データなし</td></tr>";
      }} else {{
        let maxVal = 0;
        matrix.forEach((r) => r.forEach((v) => {{ if (Number(v) > maxVal) maxVal = Number(v); }}));
        const mHead = `<thead><tr><th>mode</th>${{causes.map((c) => `<th>${{c}}</th>`).join("")}}</tr></thead>`;
        const mRows = modes.map((mode, idx) => {{
          const row = matrix[idx] || [];
          const cells = row.map((v) => {{
            const n = Number(v || 0);
            const ratio = maxVal > 0 ? (n / maxVal) : 0;
            const alpha = 0.08 + ratio * 0.6;
            return `<td style=\"background: rgba(180,83,9,${{alpha}});\">${{fmt(n)}}</td>`;
          }}).join("");
          return `<tr><td>${{mode}}</td>${{cells}}</tr>`;
        }}).join("");
        modeMatrix.innerHTML = mHead + `<tbody>${{mRows}}</tbody>`;
      }}

      const laws = fa.top_failing_laws || [];
      if (!laws.length) {{
        topLaws.innerHTML = "<tr><td>law reject データなし</td></tr>";
      }} else {{
        const lHead = "<thead><tr><th>law_id</th><th>count</th></tr></thead>";
        const lRows = laws.map((item) => `<tr><td>${{item.law_id}}</td><td>${{item.count}}</td></tr>`).join("");
        topLaws.innerHTML = lHead + `<tbody>${{lRows}}</tbody>`;
      }}
    }}

    function renderRouterTables() {{
      const router = payload.router || {{}};
      const buckets = router.buckets || [];
      const modes = router.router_modes || [];
      const causes = router.causes || [];
      const modeMatrix = router.mode_timeline_matrix || [];
      const causeMatrix = router.cause_heatmap_matrix || [];
      const confidence = router.confidence_series || [];
      const successRate = router.mode_success_rate || {{}};

      const modeTable = document.getElementById("routerModeTimelineTable");
      const causeTable = document.getElementById("routerCauseHeatmapTable");
      const confTable = document.getElementById("routerConfidenceTable");
      const srTable = document.getElementById("routerSuccessRateTable");

      if (!buckets.length || (!modes.length && !causes.length)) {{
        modeTable.innerHTML = "<tr><td>routerデータなし</td></tr>";
        causeTable.innerHTML = "<tr><td>routerデータなし</td></tr>";
      }} else {{
        const mHead = `<thead><tr><th>mode</th>${{buckets.map((b) => `<th>${{b}}</th>`).join("")}}</tr></thead>`;
        const mRows = modes.map((mode, idx) => {{
          const row = modeMatrix[idx] || [];
          const cells = row.map((v) => `<td>${{Number(v || 0)}}</td>`).join("");
          return `<tr><td>${{mode}}</td>${{cells}}</tr>`;
        }}).join("");
        modeTable.innerHTML = mHead + `<tbody>${{mRows || '<tr><td colspan=\"99\">modeデータなし</td></tr>'}}</tbody>`;

        let maxCause = 0;
        causeMatrix.forEach((r) => r.forEach((v) => {{ if (Number(v) > maxCause) maxCause = Number(v); }}));
        const cHead = `<thead><tr><th>cause</th>${{buckets.map((b) => `<th>${{b}}</th>`).join("")}}</tr></thead>`;
        const cRows = causes.map((cause, idx) => {{
          const row = causeMatrix[idx] || [];
          const cells = row.map((v) => {{
            const n = Number(v || 0);
            const ratio = maxCause > 0 ? (n / maxCause) : 0;
            const alpha = 0.08 + ratio * 0.6;
            return `<td style=\"background: rgba(15,118,110,${{alpha}});\">${{n}}</td>`;
          }}).join("");
          return `<tr><td>${{cause}}</td>${{cells}}</tr>`;
        }}).join("");
        causeTable.innerHTML = cHead + `<tbody>${{cRows || '<tr><td colspan=\"99\">causeデータなし</td></tr>'}}</tbody>`;
      }}

      if (!confidence.length) {{
        confTable.innerHTML = "<tr><td>confidenceデータなし</td></tr>";
      }} else {{
        const head = "<thead><tr><th>bucket</th><th>avg_confidence</th></tr></thead>";
        const rows = confidence.map((r) => `<tr><td>${{r.bucket}}</td><td>${{fmt(r.avg_confidence)}}</td></tr>`).join("");
        confTable.innerHTML = head + `<tbody>${{rows}}</tbody>`;
      }}

      const srModes = Object.keys(successRate);
      if (!srModes.length) {{
        srTable.innerHTML = "<tr><td>success_rateデータなし</td></tr>";
      }} else {{
        const head = "<thead><tr><th>router_selected_mode</th><th>success_rate</th></tr></thead>";
        const rows = srModes
          .sort()
          .map((m) => `<tr><td>${{m}}</td><td>${{fmt(successRate[m])}}</td></tr>`)
          .join("");
        srTable.innerHTML = head + `<tbody>${{rows}}</tbody>`;
      }}
    }}

    summaryCards();
    drawLineChart("chartSuccess", "success_rate");
    drawLineChart("chartSigma", "avg_sigma");
    drawLineChart("chartLaw", "avg_law_score");
    drawLineChart("chartCost", "avg_cost");
    drawScatter();
    renderHeatmap();
    renderWeights();
    renderRawStats();
    renderFailureAttribution();
    renderRouterTables();
  </script>
</body>
</html>
"""


def resolve_inputs(explicit_inputs: Sequence[str], log_root: str) -> List[Path]:
    files: List[Path] = []
    for item in explicit_inputs:
        p = Path(item)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("structure_metrics_*.jsonl")))
            files.extend(sorted(p.rglob("structure_metrics_*.json")))

    root = Path(log_root)
    if root.exists():
        files.extend(sorted(root.rglob("structure_metrics_*.jsonl")))
        files.extend(sorted(root.rglob("structure_metrics_*.json")))

    return list(dict.fromkeys(files))


def build_dashboard_payload(
    records: Sequence[Mapping[str, Any]],
    mode_config_path: Path,
    bucket: str = "day",
) -> Dict[str, Any]:
    summary = summarize_by_mode(list(records))
    recommended = recommended_weights(summary)
    current = load_current_mode_weights(mode_config_path)
    comparison = build_weight_comparison(current, recommended)
    ts = build_time_series(records, bucket=bucket)
    heatmap = build_mode_heatmap(records, bucket=bucket)
    scatter = build_scatter_points(records)
    failure_attribution = build_failure_attribution(records)
    router = build_router_analytics(records, bucket=bucket)

    total_success = [1.0 if bool(r.get("success")) else 0.0 for r in records if r.get("success") is not None]
    total_drift = [_safe_float(r.get("drift_after")) for r in records]
    drift_vals = [v for v in total_drift if v is not None]

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "record_count": len(records),
        "summary": {
            "success_rate": (sum(total_success) / len(total_success)) if total_success else None,
            "avg_drift_after": (sum(drift_vals) / len(drift_vals)) if drift_vals else None,
            "mode_count": len(summary),
        },
        "summary_by_mode": summary,
        "recommended_weights": recommended,
        "current_weights": current,
        "weight_comparison": comparison,
        "time_series": ts,
        "scatter_points": scatter,
        "heatmap": heatmap,
        "failure_attribution": failure_attribution,
        "router": router,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build StructureOS strategy dashboard (HTML/JSON).")
    parser.add_argument("--input", action="append", default=[], help="Input file/dir. Can repeat.")
    parser.add_argument("--log-root", default="nostall_os/parallel_logs", help="Root to scan for structure_metrics_*.jsonl")
    parser.add_argument("--mode-config", default="no_stall/config/structure_modes.json", help="Current mode config path")
    parser.add_argument("--bucket", choices=["day", "hour"], default="day", help="Time bucket granularity")
    parser.add_argument("--out-html", default="no_stall/dashboard/structure_strategy_dashboard.html")
    parser.add_argument("--out-json", default="no_stall/dashboard/structure_strategy_dashboard.json")
    args = parser.parse_args()

    files = resolve_inputs(args.input, args.log_root)
    records = _collect_timestamped_records(files)

    payload = build_dashboard_payload(records=records, mode_config_path=Path(args.mode_config), bucket=args.bucket)

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_html = Path(args.out_html)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload), encoding="utf-8")

    print(f"record_count={payload['record_count']}")
    print(f"mode_count={payload['summary']['mode_count']}")
    print(f"out_json={out_json}")
    print(f"out_html={out_html}")


if __name__ == "__main__":
    main()
