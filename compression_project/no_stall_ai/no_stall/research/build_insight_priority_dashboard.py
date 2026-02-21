"""Build dashboard for Insight Priority Routing."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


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
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def build_summary(aggregate: Dict[str, Any], ranked_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    top = sorted(ranked_rows, key=lambda x: _safe_float(x.get("priority"), 0.0), reverse=True)[:30]
    by_status: Dict[str, int] = {}
    for row in ranked_rows:
        s = str(row.get("status", "UNLINKED"))
        by_status[s] = by_status.get(s, 0) + 1

    top_clusters = aggregate.get("concept_clusters", {})
    if not isinstance(top_clusters, dict):
        top_clusters = {}

    return {
        "generated_utc": aggregate.get("generated_utc", ""),
        "count": len(ranked_rows),
        "status_counts": by_status,
        "top_clusters": dict(list(top_clusters.items())[:10]),
        "top_insights": top,
        "avg_priority": round(
            (sum(_safe_float(x.get("priority"), 0.0) for x in ranked_rows) / len(ranked_rows))
            if ranked_rows
            else 0.0,
            6,
        ),
    }


def render_html(aggregate: Dict[str, Any], summary: Dict[str, Any], src_json: str, src_jsonl: str) -> str:
    data = json.dumps({"aggregate": aggregate, "summary": summary}, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Priority Routing</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    table {{ width:100%; border-collapse:collapse; }}
    th, td {{ border:1px solid #e5e7eb; padding:6px 8px; font-size:12px; text-align:left; }}
    th {{ background:#f3f4f6; }}
    .mono {{ font-family:Consolas, monospace; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Insight Priority Routing (C)</h2>
      <div>aggregate: <span class="mono">{src_json}</span></div>
      <div>ranked: <span class="mono">{src_jsonl}</span></div>
      <div>count: <span id="count"></span> / avg_priority: <span id="avg"></span></div>
      <div>status_counts: <span id="status_counts"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="cluster_plot"></div></div>
      <div class="card"><div id="status_pie"></div></div>
      <div class="card"><h3>Top Insight Priority</h3><div id="top_table"></div></div>
      <div class="card"><h3>Top Reasons</h3><div id="reason_table"></div></div>
    </div>
  </div>
<script>
const D = {data};
const A = D.aggregate || {{}};
const S = D.summary || {{}};
document.getElementById("count").textContent = S.count ?? 0;
document.getElementById("avg").textContent = Number(S.avg_priority || 0).toFixed(3);
document.getElementById("status_counts").textContent = JSON.stringify(S.status_counts || {{}});

const clusters = S.top_clusters || {{}};
Plotly.newPlot(
  "cluster_plot",
  [{{ x: Object.keys(clusters), y: Object.values(clusters), type: "bar", marker: {{ color: "#1f5b8f" }} }}],
  {{ title: "Top Cluster Priority", margin: {{ l:50, r:12, t:44, b:90 }} }},
  {{ responsive: true }}
);

const st = S.status_counts || {{}};
Plotly.newPlot(
  "status_pie",
  [{{ labels: Object.keys(st), values: Object.values(st), type: "pie" }}],
  {{ title: "Insight Status Composition", margin: {{ l:8, r:8, t:44, b:8 }} }},
  {{ responsive: true }}
);

function toTable(rows, cols) {{
  if (!rows || rows.length === 0) return "<div>no rows</div>";
  const head = "<thead><tr>" + cols.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
  const body = "<tbody>" + rows.map(r => "<tr>" + cols.map(c => `<td>${{r[c] ?? ''}}</td>`).join("") + "</tr>").join("") + "</tbody>";
  return `<table>${{head}}${{body}}</table>`;
}}

const topRows = (S.top_insights || []).map(x => ({{
  insight_id: x.insight_id,
  concept: x.concept,
  priority: Number(x.priority || 0).toFixed(3),
  status: x.status
}}));
document.getElementById("top_table").innerHTML = toTable(topRows, ["insight_id", "concept", "priority", "status"]);

const reasonRows = (S.top_insights || []).map(x => ({{
  insight_id: x.insight_id,
  priority: Number(x.priority || 0).toFixed(3),
  reason: x.reason || ""
}}));
document.getElementById("reason_table").innerHTML = toTable(reasonRows, ["insight_id", "priority", "reason"]);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight priority dashboard.")
    parser.add_argument("--input-json", default="no_stall/research/insight_priority.json")
    parser.add_argument("--input-jsonl", default="no_stall/research/insight_priority_ranked.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/insight_priority_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/insight_priority_summary.json")
    args = parser.parse_args()

    aggregate = _read_json(Path(args.input_json))
    ranked = _read_jsonl(Path(args.input_jsonl))
    summary = build_summary(aggregate, ranked)

    out_html = Path(args.output_html)
    out_json = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(aggregate, summary, args.input_json, args.input_jsonl), encoding="utf-8")
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"summary_json={out_json}")


if __name__ == "__main__":
    main()
