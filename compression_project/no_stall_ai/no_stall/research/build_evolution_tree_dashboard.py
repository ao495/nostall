"""Build Evolution Tree dashboard from evolution tree summary."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _count_by_key(rows: List[Dict[str, Any]], key: str) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for row in rows:
        name = str(row.get(key, "unknown"))
        out[name] = out.get(name, 0) + 1
    return out


def build_payload(summary: Dict[str, Any]) -> Dict[str, Any]:
    nodes = summary.get("nodes", [])
    edges = summary.get("edges", [])
    events = summary.get("events", [])
    if not isinstance(nodes, list):
        nodes = []
    if not isinstance(edges, list):
        edges = []
    if not isinstance(events, list):
        events = []
    return {
        "generated_utc": str(summary.get("generated_utc", "")),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "event_count": len(events),
        "nodes": nodes,
        "edges": edges,
        "events": events,
        "node_kind_counts": _count_by_key(nodes, "kind"),
        "event_counts": _count_by_key(events, "event"),
    }


def render_html(payload: Dict[str, Any], source: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Evolution Tree Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family: "Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #ddd; border-radius:10px; margin-bottom:12px; padding:8px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:980px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Evolution Tree Dashboard</h2>
      <div>source: {source}</div>
      <div>generated_utc: <span id="gen"></span></div>
      <div>nodes: <span id="nodes"></span> / edges: <span id="edges"></span> / events: <span id="events"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="graph_plot"></div></div>
      <div class="card"><div id="kind_plot"></div></div>
      <div class="card"><div id="event_plot"></div></div>
      <div class="card"><div id="timeline_plot"></div></div>
    </div>
  </div>
<script>
const D = {data};
document.getElementById("gen").textContent = D.generated_utc;
document.getElementById("nodes").textContent = D.node_count;
document.getElementById("edges").textContent = D.edge_count;
document.getElementById("events").textContent = D.event_count;
const base = {{ paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:16,t:44,b:48}} }};

// Build graph traces
const nodeById = Object.fromEntries(D.nodes.map(n => [n.id, n]));
const edgeTraces = [];
for (const e of D.edges) {{
  const s = nodeById[e.source];
  const t = nodeById[e.target];
  if (!s || !t) continue;
  edgeTraces.push({{
    x: [s.x, t.x],
    y: [s.y, t.y],
    mode: "lines",
    type: "scatter",
    line: {{ width: 1 + (e.weight || 0), color: "rgba(90,120,170,0.35)" }},
    hoverinfo: "text",
    text: [`${{e.relation}}: ${{e.source}} -> ${{e.target}}`],
    showlegend: false
  }});
}}
const colorMap = {{
  concept: "#2f855a",
  law_hyper: "#2b6cb0",
  law_file: "#805ad5",
  archive: "#c53030"
}};
const nodeTrace = {{
  x: D.nodes.map(n => n.x),
  y: D.nodes.map(n => n.y),
  mode: "markers+text",
  type: "scatter",
  text: D.nodes.map(n => n.label),
  textposition: "top center",
  marker: {{
    size: D.nodes.map(n => n.kind === "concept" ? 9 : 12),
    color: D.nodes.map(n => colorMap[n.kind] || "#4a5568")
  }},
  hovertext: D.nodes.map(n => `${{n.id}}<br>kind=${{n.kind}}<br>state=${{n.state || ""}}`)
}};
Plotly.newPlot("graph_plot", [...edgeTraces, nodeTrace], {{
  ...base,
  title: "Evolution Graph (Concept -> Law -> Archive)",
  xaxis: {{ visible: false }},
  yaxis: {{ visible: false }}
}}, {{responsive:true}});

Plotly.newPlot("kind_plot",[
  {{x:Object.keys(D.node_kind_counts), y:Object.values(D.node_kind_counts), type:"bar", name:"node kinds"}}
],{{...base,title:"Node Kind Counts"}},{{responsive:true}});

Plotly.newPlot("event_plot",[
  {{x:Object.keys(D.event_counts), y:Object.values(D.event_counts), type:"bar", name:"events"}}
],{{...base,title:"Event Counts"}},{{responsive:true}});

const tcount = D.events.reduce((acc, e) => {{
  const ts = e.timestamp || "";
  if (!ts) return acc;
  acc[ts] = (acc[ts] || 0) + 1;
  return acc;
}}, {{}});
Plotly.newPlot("timeline_plot",[
  {{x:Object.keys(tcount), y:Object.values(tcount), mode:"lines+markers", name:"events over time"}}
],{{...base,title:"Evolution Event Timeline"}},{{responsive:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build evolution tree dashboard.")
    parser.add_argument("--input-json", default="no_stall/research/evolution_tree_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/evolution_tree_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/evolution_tree_data.json")
    args = parser.parse_args()

    summary = _read_json(Path(args.input_json))
    payload = build_payload(summary)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload, args.input_json), encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
