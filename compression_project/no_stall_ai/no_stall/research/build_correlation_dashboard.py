"""Build correlation dashboard from correlation_report.json."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _matrix_from_map(features: List[str], matrix_map: Dict[str, Dict[str, Any]]) -> List[List[float | None]]:
    z: List[List[float | None]] = []
    for a in features:
        row: List[float | None] = []
        for b in features:
            val = matrix_map.get(a, {}).get(b)
            row.append(float(val) if isinstance(val, (int, float)) else None)
        z.append(row)
    return z


def _best_pair(report: Dict[str, Any]) -> Tuple[str, str]:
    pairs = report.get("top_pairs", []) or report.get("top_pairs_all", [])
    if pairs:
        p = pairs[0]
        return str(p.get("feature_x")), str(p.get("feature_y"))
    feats = report.get("features", [])
    if len(feats) >= 2:
        return feats[0], feats[1]
    return "", ""


def _scatter_for_pair(rows: List[Dict[str, Any]], x_key: str, y_key: str) -> Dict[str, List[float]]:
    xs: List[float] = []
    ys: List[float] = []
    labels: List[str] = []
    for r in rows:
        xv = r.get(x_key)
        yv = r.get(y_key)
        if not isinstance(xv, (int, float)) or not isinstance(yv, (int, float)):
            continue
        xs.append(float(xv))
        ys.append(float(yv))
        labels.append(str(r.get("date", "")))
    return {"x": xs, "y": ys, "labels": labels}


def render_html(payload: Dict[str, Any], source_path: str) -> str:
    data_json = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Correlation Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f7f5fb;
      --card: #ffffff;
      --line: #ded8eb;
      --ink: #201f28;
    }}
    body {{
      margin: 0;
      background: linear-gradient(180deg, #f2ecff 0%, var(--bg) 55%);
      color: var(--ink);
      font-family: "Segoe UI", "Yu Gothic UI", sans-serif;
    }}
    .wrap {{
      max-width: 1360px;
      margin: 24px auto;
      padding: 0 16px 24px;
    }}
    .head {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 12px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 12px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 8px;
      min-height: 320px;
    }}
    @media (min-width: 980px) {{
      .grid {{
        grid-template-columns: 1fr 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="head">
      <h2>NoStall Correlation Dashboard</h2>
      <div>source: {source_path}</div>
      <div>merged_daily_rows: <span id="row_count"></span> / numeric_features: <span id="feat_count"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="pearson_heatmap"></div></div>
      <div class="card"><div id="spearman_heatmap"></div></div>
      <div class="card"><div id="top_pairs_bar"></div></div>
      <div class="card"><div id="scatter_top_pair"></div></div>
    </div>
  </div>
  <script>
    const D = {data_json};
    document.getElementById("row_count").textContent = D.counts.merged_daily_rows;
    document.getElementById("feat_count").textContent = D.features.length;
    const base = {{
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      margin: {{ l: 70, r: 16, t: 44, b: 70 }},
      font: {{ family: "Segoe UI, Yu Gothic UI, sans-serif", color: "#201f28" }}
    }};

    Plotly.newPlot("pearson_heatmap", [{{
      x: D.features, y: D.features, z: D.pearson_matrix, type: "heatmap",
      zmin: -1, zmax: 1, colorscale: "RdBu"
    }}], {{ ...base, title: "pearson correlation heatmap" }}, {{responsive: true}});

    Plotly.newPlot("spearman_heatmap", [{{
      x: D.features, y: D.features, z: D.spearman_matrix, type: "heatmap",
      zmin: -1, zmax: 1, colorscale: "RdBu"
    }}], {{ ...base, title: "spearman correlation heatmap" }}, {{responsive: true}});

    Plotly.newPlot("top_pairs_bar", [{{
      x: D.top_pair_labels,
      y: D.top_pair_abs_pearson,
      type: "bar",
      marker: {{ color: "#6d4c9f" }}
    }}], {{
      ...base,
      title: "top correlation pairs (|pearson|)",
      xaxis: {{ tickangle: -35 }}
    }}, {{responsive: true}});

    Plotly.newPlot("scatter_top_pair", [{{
      x: D.scatter.x,
      y: D.scatter.y,
      mode: "markers",
      text: D.scatter.labels,
      marker: {{ size: 8, color: "#1f5b8f" }},
      name: "daily points"
    }}], {{
      ...base,
      title: "top pair scatter: " + D.scatter.x_name + " vs " + D.scatter.y_name,
      xaxis: {{ title: D.scatter.x_name }},
      yaxis: {{ title: D.scatter.y_name }}
    }}, {{responsive: true}});
  </script>
</body>
</html>
"""


def build_payload(report: Dict[str, Any]) -> Dict[str, Any]:
    features = report.get("features", [])
    pearson = report.get("pearson", {})
    spearman = report.get("spearman", {})
    pearson_matrix = _matrix_from_map(features, pearson)
    spearman_matrix = _matrix_from_map(features, spearman)
    top_pairs = report.get("top_pairs", []) or report.get("top_pairs_all", [])
    top_pairs = top_pairs[:20]
    top_labels = [f"{p.get('feature_x')} <> {p.get('feature_y')}" for p in top_pairs]
    top_abs = [float(p.get("abs_pearson", 0.0)) for p in top_pairs]
    x_name, y_name = _best_pair(report)
    scatter = _scatter_for_pair(report.get("merged_rows", []), x_name, y_name) if x_name and y_name else {"x": [], "y": [], "labels": []}
    scatter["x_name"] = x_name
    scatter["y_name"] = y_name
    return {
        "counts": report.get("counts", {}),
        "features": features,
        "pearson_matrix": pearson_matrix,
        "spearman_matrix": spearman_matrix,
        "top_pair_labels": top_labels,
        "top_pair_abs_pearson": top_abs,
        "scatter": scatter,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build correlation dashboard from correlation report.")
    parser.add_argument("--report", default="no_stall/research/correlation_report.json")
    parser.add_argument("--output-html", default="no_stall/research/correlation_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/correlation_data.json")
    args = parser.parse_args()

    report_path = Path(args.report)
    report = _load_json(report_path)
    payload = build_payload(report)
    html = render_html(payload, str(report_path))

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
