"""Build dashboard for Insight Injection / Auto-Genesis."""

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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_summary(summary_json: Dict[str, Any], rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    recent = rows[-100:] if len(rows) > 100 else rows
    top_weight = sorted(recent, key=lambda x: _safe_float(x.get("injection_weight"), 0.0), reverse=True)[:30]
    by_type: Dict[str, int] = {}
    by_cluster: Dict[str, int] = {}
    for row in recent:
        t = str(row.get("injection_type", "unknown"))
        by_type[t] = by_type.get(t, 0) + 1
        c = str(row.get("cluster_id", ""))
        by_cluster[c] = by_cluster.get(c, 0) + 1

    return {
        "generated_utc": summary_json.get("generated_utc", ""),
        "count_recent": len(recent),
        "count_total": len(rows),
        "type_breakdown_recent": by_type,
        "cluster_distribution_recent": by_cluster,
        "average_injection_weight": round(
            sum(_safe_float(x.get("injection_weight"), 0.0) for x in recent) / len(recent) if recent else 0.0,
            6,
        ),
        "top_weight_rows": top_weight,
        "engine_summary": summary_json,
    }


def render_html(summary: Dict[str, Any], src_summary: str, src_jsonl: str) -> str:
    data = json.dumps(summary, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Injection</title>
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
      <h2>Insight Injection / Auto-Genesis</h2>
      <div>summary source: <span class="mono">{src_summary}</span></div>
      <div>log source: <span class="mono">{src_jsonl}</span></div>
      <div>recent count: <span id="recent_count"></span>, avg_weight: <span id="avg_w"></span></div>
      <div>type breakdown: <span id="type_breakdown"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="type_plot"></div></div>
      <div class="card"><div id="cluster_plot"></div></div>
      <div class="card"><h3>Top Injection Weight</h3><div id="top_table"></div></div>
      <div class="card"><h3>Generated Insight Samples</h3><div id="sample_table"></div></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("recent_count").textContent = S.count_recent ?? 0;
document.getElementById("avg_w").textContent = Number(S.average_injection_weight || 0).toFixed(3);
document.getElementById("type_breakdown").textContent = JSON.stringify(S.type_breakdown_recent || {{}});

const t = S.type_breakdown_recent || {{}};
Plotly.newPlot(
  "type_plot",
  [{{ labels: Object.keys(t), values: Object.values(t), type: "pie" }}],
  {{ title: "Injection Type Breakdown", margin: {{ l:8, r:8, t:44, b:8 }} }},
  {{ responsive: true }}
);

const c = S.cluster_distribution_recent || {{}};
Plotly.newPlot(
  "cluster_plot",
  [{{ x: Object.keys(c), y: Object.values(c), type: "bar", marker: {{ color: "#1f5b8f" }} }}],
  {{ title: "Cluster Distribution", margin: {{ l:50, r:12, t:44, b:90 }} }},
  {{ responsive: true }}
);

function toTable(rows, cols) {{
  if (!rows || rows.length === 0) return "<div>no rows</div>";
  const head = "<thead><tr>" + cols.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
  const body = "<tbody>" + rows.map(r => "<tr>" + cols.map(c => `<td>${{r[c] ?? ''}}</td>`).join("") + "</tr>").join("") + "</tbody>";
  return `<table>${{head}}${{body}}</table>`;
}}

const topRows = (S.top_weight_rows || []).map(x => ({{
  timestamp: x.timestamp || "",
  type: x.injection_type || "",
  concept: x.origin_concept || "",
  weight: Number(x.injection_weight || 0).toFixed(3),
  score: Number(x.score || 0).toFixed(3)
}}));
document.getElementById("top_table").innerHTML = toTable(topRows, ["timestamp", "type", "concept", "weight", "score"]);

const sampleRows = (S.top_weight_rows || []).map(x => ({{
  type: x.injection_type || "",
  concept: x.origin_concept || "",
  generated_insight: x.generated_insight || ""
}}));
document.getElementById("sample_table").innerHTML = toTable(sampleRows, ["type", "concept", "generated_insight"]);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight injection dashboard.")
    parser.add_argument("--summary-json", default="no_stall/research/generated_insights_summary.json")
    parser.add_argument("--generated-jsonl", default="no_stall/research/generated_insights.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/insight_injection_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/insight_injection_summary.json")
    args = parser.parse_args()

    engine_summary = _read_json(Path(args.summary_json))
    rows = _read_jsonl(Path(args.generated_jsonl))
    summary = build_summary(engine_summary, rows)

    out_html = Path(args.output_html)
    out_json = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(summary, args.summary_json, args.generated_jsonl), encoding="utf-8")
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"summary_json={out_json}")


if __name__ == "__main__":
    main()
