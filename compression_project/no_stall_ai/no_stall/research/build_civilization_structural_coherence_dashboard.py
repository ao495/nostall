"""Build dashboard for Civilization Structural-Coherence (45th line)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_payload(core: Dict[str, Any], actions: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "timestamp": str(core.get("timestamp", "")),
        "coherence_index": round(_safe_float(core.get("coherence_index"), 0.0), 4),
        "fracture_score": round(_safe_float(core.get("fracture_score"), 0.0), 4),
        "redundancy_score": round(_safe_float(core.get("redundancy_score"), 0.0), 4),
        "entropy_score": round(_safe_float(core.get("entropy_score"), 0.0), 4),
        "cluster_harmony": round(_safe_float(core.get("cluster_harmony"), 0.0), 4),
        "causal_alignment": round(_safe_float(core.get("causal_alignment"), 0.0), 4),
        "chaos_level": str(core.get("chaos_level", "Low")),
        "coherence_phase": str(core.get("coherence_phase", "Normalize")),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "top_actions": actions.get("top_actions", []) if isinstance(actions.get("top_actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
    }


def render_html(payload: Dict[str, Any], src_core: str, src_actions: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Structural-Coherence</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1320px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Structural-Coherence</h2>
      <div>source: <code>{src_core}</code> / <code>{src_actions}</code> / <code>{src_summary}</code></div>
      <div>phase: <b id="phase"></b> | coherence_index: <b id="idx"></b> | chaos: <b id="chaos"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="index_plot"></div></div>
      <div class="card"><div id="metrics_plot"></div></div>
      <div class="card"><div id="actions_plot"></div></div>
      <div class="card"><div id="snapshot_plot"></div></div>
      <div class="card">
        <h3>Top Actions</h3>
        <pre id="top_actions"></pre>
      </div>
      <div class="card">
        <h3>Summary</h3>
        <pre id="summary"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.coherence_phase || "";
document.getElementById("idx").textContent = Number(S.coherence_index||0).toFixed(4);
document.getElementById("chaos").textContent = S.chaos_level || "";

Plotly.newPlot("index_plot", [{{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.coherence_index||0),
  gauge:{{
    axis:{{range:[0,1]}},
    bar:{{color:"#1f5b8f"}},
    steps:[
      {{range:[0,0.35], color:"#fde2e2"}},
      {{range:[0.35,0.65], color:"#fff3bf"}},
      {{range:[0.65,1], color:"#d3f9d8"}}
    ]
  }}
}}], {{title:"Coherence Index"}}, {{responsive:true}});

Plotly.newPlot("metrics_plot", [{{
  x:["fracture","entropy","redundancy","harmony","causal_alignment"],
  y:[
    Number(S.fracture_score||0),
    Number(S.entropy_score||0),
    Number(S.redundancy_score||0),
    Number(S.cluster_harmony||0),
    Number(S.causal_alignment||0)
  ],
  type:"bar",
  marker:{{color:["#ef4444","#f59e0b","#6b7280","#16a34a","#2563eb"]}}
}}], {{title:"Structural Metrics", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const allActions = Array.isArray(S.actions) ? S.actions : [];
Plotly.newPlot("actions_plot", [{{
  x:allActions.map(a=>String(a.action||"")),
  y:allActions.map(a=>Number(a.strength||0)),
  type:"bar",
  marker:{{color:"#1f5b8f"}}
}}], {{title:"Proposed Structural Actions"}}, {{responsive:true}});

Plotly.newPlot("snapshot_plot", [{{
  z:[[
    Number(S.coherence_index||0),
    Number(S.fracture_score||0),
    Number(S.entropy_score||0),
    Number(S.redundancy_score||0)
  ]],
  x:["coherence","fracture","entropy","redundancy"],
  y:["state"],
  type:"heatmap",
  colorscale:"YlGnBu",
  zmin:0,
  zmax:1
}}], {{title:"Lattice Snapshot"}}, {{responsive:true}});

document.getElementById("top_actions").textContent = JSON.stringify(S.top_actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Structural-Coherence dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_structural_coherence.json")
    parser.add_argument("--actions-json", default="no_stall/research/civilization_structural_coherence_actions.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_structural_coherence_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_structural_coherence_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_structural_coherence_dashboard.json")
    args = parser.parse_args()

    core = _read_json(Path(args.core_json))
    actions = _read_json(Path(args.actions_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_payload(core, actions, summary)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.core_json, args.actions_json, args.summary_json), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_structural_coherence_dashboard_html={p_html}")
    print(f"civilization_structural_coherence_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
