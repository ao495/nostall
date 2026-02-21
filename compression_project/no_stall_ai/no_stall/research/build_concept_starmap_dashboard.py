"""Build Concept StarMap dashboard HTML/summary."""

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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _rows_by_status(nodes: List[Dict[str, Any]], status: str) -> List[Dict[str, Any]]:
    rows = [n for n in nodes if str(n.get("status", "")) == status]
    return sorted(
        rows,
        key=lambda x: (_safe_float(x.get("density"), 0.0), len(x.get("laws_linked", []))),
        reverse=True,
    )


def build_summary(starmap: Dict[str, Any]) -> Dict[str, Any]:
    nodes = starmap.get("nodes", []) if isinstance(starmap.get("nodes"), list) else []
    edges = starmap.get("edges", []) if isinstance(starmap.get("edges"), list) else []
    meta = starmap.get("meta", {}) if isinstance(starmap.get("meta"), dict) else {}

    return {
        "generated_utc": meta.get("generated_utc", ""),
        "concept_count": int(meta.get("concept_count", len(nodes))),
        "edge_count": int(meta.get("edge_count", len(edges))),
        "avg_similarity": _safe_float(meta.get("avg_similarity", 0.0), 0.0),
        "status_counts": meta.get("status_counts", {}),
        "growing_clusters": _rows_by_status(nodes, "GROWING")[:20],
        "decline_clusters": _rows_by_status(nodes, "DECLINE")[:20],
        "retired_clusters": _rows_by_status(nodes, "RETIRED")[:20],
    }


def render_html(starmap: Dict[str, Any], summary: Dict[str, Any], src_json: str) -> str:
    data = json.dumps(starmap, ensure_ascii=False)
    summary_json = json.dumps(summary, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Concept StarMap</title>
  <script src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1380px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:1000px) {{ .grid {{ grid-template-columns:2fr 1fr; }} }}
    #network {{ width:100%; height:760px; border:1px solid #e5e7eb; border-radius:8px; background:#fff; }}
    table {{ width:100%; border-collapse:collapse; }}
    th, td {{ border:1px solid #e5e7eb; padding:6px 8px; font-size:12px; text-align:left; }}
    th {{ background:#f3f4f6; }}
    .mono {{ font-family:Consolas, monospace; }}
    .mini {{ font-size:12px; color:#4b5563; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Concept StarMap (B)</h2>
      <div class="mini">source: <span class="mono">{src_json}</span></div>
      <div class="mini">concepts=<span id="concept_count"></span>, edges=<span id="edge_count"></span>, avg_similarity=<span id="avg_similarity"></span></div>
      <div class="mini">status_counts=<span id="status_counts"></span></div>
    </div>
    <div class="grid">
      <div class="card">
        <div id="network"></div>
      </div>
      <div class="card">
        <h3>GROWING</h3>
        <div id="growing"></div>
        <h3>DECLINE</h3>
        <div id="decline"></div>
        <h3>RETIRED</h3>
        <div id="retired"></div>
      </div>
    </div>
  </div>
<script>
const G = {data};
const S = {summary_json};
document.getElementById("concept_count").textContent = S.concept_count ?? 0;
document.getElementById("edge_count").textContent = S.edge_count ?? 0;
document.getElementById("avg_similarity").textContent = Number(S.avg_similarity || 0).toFixed(3);
document.getElementById("status_counts").textContent = JSON.stringify(S.status_counts || {{}});

const nodes = new vis.DataSet((G.nodes || []).map(n => ({{
  id: n.id,
  label: n.signal || n.id,
  color: n.color || "#8899aa",
  value: Math.max(1, Number(n.density || 1)),
  title: `id: ${{n.id}}<br>status: ${{n.status}}<br>density: ${{n.density}}<br>avg_delta: ${{n.avg_delta}}<br>laws: ${{(n.laws_linked||[]).join(", ")}}`
}})));

const edges = new vis.DataSet((G.edges || []).map(e => ({{
  from: e.source,
  to: e.target,
  value: Number(e.weight || 0),
  width: Math.max(1, Number(e.weight || 0) * 6),
  title: `weight: ${{Number(e.weight || 0).toFixed(3)}}`
}})));

const container = document.getElementById("network");
const network = new vis.Network(container, {{ nodes, edges }}, {{
  nodes: {{
    shape: "dot",
    scaling: {{ min: 8, max: 28 }},
    borderWidth: 1,
    font: {{ size: 12 }}
  }},
  edges: {{
    smooth: true,
    color: {{ color: "#9ca3af", highlight: "#4b5563" }}
  }},
  physics: {{
    enabled: true,
    barnesHut: {{
      gravitationalConstant: -5000,
      springLength: 130,
      springConstant: 0.035
    }},
    stabilization: {{ iterations: 250 }}
  }},
  interaction: {{ hover: true, navigationButtons: true, keyboard: true }}
}});

function tableHtml(rows) {{
  if (!rows || rows.length === 0) return "<div class='mini'>no rows</div>";
  const cols = ["id", "signal", "density", "status", "laws_linked"];
  const head = "<thead><tr>" + cols.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
  const body = "<tbody>" + rows.map(r => "<tr>" +
    cols.map(c => {{
      const v = c === "laws_linked" ? (r[c] || []).join(",") : (r[c] ?? "");
      return `<td>${{v}}</td>`;
    }}).join("") + "</tr>").join("") + "</tbody>";
  return `<table>${{head}}${{body}}</table>`;
}}
document.getElementById("growing").innerHTML = tableHtml(S.growing_clusters);
document.getElementById("decline").innerHTML = tableHtml(S.decline_clusters);
document.getElementById("retired").innerHTML = tableHtml(S.retired_clusters);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Concept StarMap dashboard.")
    parser.add_argument("--input-json", default="no_stall/research/concept_starmap.json")
    parser.add_argument("--output-html", default="no_stall/research/concept_starmap_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/concept_starmap_summary.json")
    args = parser.parse_args()

    starmap = _read_json(Path(args.input_json))
    summary = build_summary(starmap)

    out_html = Path(args.output_html)
    out_summary = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)

    out_html.write_text(render_html(starmap, summary, args.input_json), encoding="utf-8")
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"summary_json={out_summary}")


if __name__ == "__main__":
    main()
