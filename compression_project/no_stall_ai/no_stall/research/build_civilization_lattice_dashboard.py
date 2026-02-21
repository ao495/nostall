"""Build dashboard for Civilization Lattice."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _compute_positions(nodes: List[Dict[str, Any]]) -> Dict[str, Tuple[float, float]]:
    pos: Dict[str, Tuple[float, float]] = {}
    if not nodes:
        return pos
    concepts = [n for n in nodes if n.get("type") == "concept"]
    laws = [n for n in nodes if n.get("type") == "law"]
    for idx, n in enumerate(concepts):
        ang = (2 * math.pi * idx) / max(1, len(concepts))
        pos[str(n.get("id", ""))] = (math.cos(ang), math.sin(ang))
    for idx, n in enumerate(laws):
        ang = (2 * math.pi * idx) / max(1, len(laws))
        pos[str(n.get("id", ""))] = (1.9 * math.cos(ang), 1.9 * math.sin(ang))
    return pos


def _comment(metrics: Dict[str, Any]) -> str:
    t = _safe_float(metrics.get("tension"), 0.0)
    c = _safe_float(metrics.get("cohesion"), 0.0)
    e = _safe_float(metrics.get("entropy"), 0.0)
    center = metrics.get("center_of_mass", {}) if isinstance(metrics.get("center_of_mass"), dict) else {}
    s = _safe_float(center.get("signal"), 0.0)
    k = _safe_float(center.get("constraint"), 0.0)
    d = _safe_float(center.get("delta"), 0.0)
    return (
        f"文明の張力は {t:.2f}、結束は {c:.2f}、混乱度は {e:.2f}。"
        f"重心(signal {s:.2f}, constraint {k:.2f}, delta {d:.2f}) を維持しています。"
    )


def build_summary(lattice: Dict[str, Any]) -> Dict[str, Any]:
    metrics = lattice.get("lattice_metrics", {}) if isinstance(lattice.get("lattice_metrics"), dict) else {}
    return {
        "timestamp": str(lattice.get("timestamp", "")),
        "node_count": int(_safe_float(metrics.get("counts", {}).get("node_count"), 0.0))
        if isinstance(metrics.get("counts"), dict)
        else 0,
        "edge_count": int(_safe_float(metrics.get("counts", {}).get("edge_count"), 0.0))
        if isinstance(metrics.get("counts"), dict)
        else 0,
        "tension": round(_safe_float(metrics.get("tension"), 0.0), 4),
        "entropy": round(_safe_float(metrics.get("entropy"), 0.0), 4),
        "cohesion": round(_safe_float(metrics.get("cohesion"), 0.0), 4),
        "center_of_mass": metrics.get("center_of_mass", {}) if isinstance(metrics.get("center_of_mass"), dict) else {},
        "critical_nodes": metrics.get("critical_nodes", []) if isinstance(metrics.get("critical_nodes"), list) else [],
        "comment": _comment(metrics),
    }


def render_html(lattice: Dict[str, Any], summary: Dict[str, Any], src_json: str) -> str:
    nodes = lattice.get("nodes", []) if isinstance(lattice.get("nodes"), list) else []
    edges = lattice.get("edges", []) if isinstance(lattice.get("edges"), list) else []
    pos = _compute_positions([n for n in nodes if isinstance(n, dict)])
    node_data = []
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id", ""))
        x, y = pos.get(nid, (0.0, 0.0))
        node_data.append(
            {
                "id": nid,
                "type": str(n.get("type", "")),
                "x": x,
                "y": y,
                "strength": _safe_float(n.get("strength"), 0.0),
            }
        )
    edge_data = []
    for e in edges:
        if not isinstance(e, dict):
            continue
        s = str(e.get("source", ""))
        t = str(e.get("target", ""))
        sx, sy = pos.get(s, (0.0, 0.0))
        tx, ty = pos.get(t, (0.0, 0.0))
        edge_data.append({"sx": sx, "sy": sy, "tx": tx, "ty": ty, "w": _safe_float(e.get("weight"), 0.0)})

    payload = {
        "summary": summary,
        "nodes": node_data,
        "edges": edge_data,
    }
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Lattice</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    ul {{ margin:8px 0 0 16px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Lattice</h2>
      <div>source: <code>{src_json}</code></div>
      <div id="comment"></div>
    </div>
    <div class="grid">
      <div class="card"><div id="network_plot"></div></div>
      <div class="card"><div id="metrics_plot"></div></div>
      <div class="card"><div id="center_plot"></div></div>
      <div class="card">
        <h3>Critical Nodes</h3>
        <ul id="critical_nodes"></ul>
      </div>
    </div>
  </div>
<script>
const P = {data};
const S = P.summary || {{}};
document.getElementById("comment").textContent = S.comment || "";

const edgeTraces = [];
for (const e of (P.edges || [])) {{
  edgeTraces.push({{
    x: [e.sx, e.tx],
    y: [e.sy, e.ty],
    mode: "lines",
    line: {{ width: 1 + 3*Number(e.w || 0), color: "rgba(120,120,120,0.35)" }},
    hoverinfo: "skip",
    showlegend: false
  }});
}}
const concepts = (P.nodes || []).filter(n => n.type === "concept");
const laws = (P.nodes || []).filter(n => n.type === "law");
edgeTraces.push({{
  x: concepts.map(n => n.x),
  y: concepts.map(n => n.y),
  mode: "markers+text",
  text: concepts.map(n => n.id),
  textposition: "top center",
  marker: {{ size: concepts.map(n => 10 + 16*Number(n.strength || 0)), color: "#2563eb" }},
  name: "concept"
}});
edgeTraces.push({{
  x: laws.map(n => n.x),
  y: laws.map(n => n.y),
  mode: "markers+text",
  text: laws.map(n => n.id),
  textposition: "bottom center",
  marker: {{ size: laws.map(n => 10 + 16*Number(n.strength || 0)), color: "#f59e0b" }},
  name: "law"
}});
Plotly.newPlot("network_plot", edgeTraces, {{
  title: "Lattice Network",
  margin: {{ l: 20, r: 20, t: 40, b: 20 }},
  xaxis: {{ visible: false }},
  yaxis: {{ visible: false }},
}}, {{ responsive: true }});

Plotly.newPlot("metrics_plot", [{{
  x: ["tension","cohesion","entropy"],
  y: [Number(S.tension||0), Number(S.cohesion||0), Number(S.entropy||0)],
  type: "bar",
  marker: {{ color: ["#ef4444", "#22c55e", "#a855f7"] }}
}}], {{
  title: "Lattice Metrics",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0,1] }}
}}, {{ responsive: true }});

const center = S.center_of_mass || {{}};
Plotly.newPlot("center_plot", [{{
  x: ["signal","constraint","delta"],
  y: [Number(center.signal||0), Number(center.constraint||0), Number(center.delta||0)],
  type: "bar",
  marker: {{ color: ["#3b82f6","#16a34a","#d97706"] }}
}}], {{
  title: "Center of Mass",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [-1,1] }}
}}, {{ responsive: true }});

const ul = document.getElementById("critical_nodes");
for (const n of (Array.isArray(S.critical_nodes) ? S.critical_nodes : [])) {{
  const li = document.createElement("li");
  li.textContent = n;
  ul.appendChild(li);
}}
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Lattice dashboard.")
    parser.add_argument("--lattice-json", default="no_stall/research/civilization_lattice.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_lattice_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_lattice_summary.json")
    args = parser.parse_args()

    lattice = _read_json(Path(args.lattice_json))
    summary = build_summary(lattice)

    out_html = Path(args.output_html)
    out_summary = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(lattice, summary, args.lattice_json), encoding="utf-8")
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_lattice_dashboard_html={out_html}")
    print(f"civilization_lattice_summary_json={out_summary}")


if __name__ == "__main__":
    main()
