"""Build dashboard for Civilization Structural-Evolution (44th line)."""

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
        "evolution_phase": str(core.get("evolution_phase", "None")),
        "structural_pressure": round(_safe_float(core.get("structural_pressure"), 0.0), 4),
        "weak_point_pressure": round(_safe_float(core.get("weak_point_pressure"), 0.0), 4),
        "evolution_vector": core.get("evolution_vector", {}) if isinstance(core.get("evolution_vector"), dict) else {},
        "rewire_actions": core.get("rewire_actions", []) if isinstance(core.get("rewire_actions"), list) else [],
        "expand_actions": core.get("expand_actions", []) if isinstance(core.get("expand_actions"), list) else [],
        "contract_actions": core.get("contract_actions", []) if isinstance(core.get("contract_actions"), list) else [],
        "expected_ci_gain": round(_safe_float(core.get("expected_ci_gain"), 0.0), 4),
        "risk_level": str(core.get("risk_level", "High")),
        "top_actions": actions.get("top_actions", []) if isinstance(actions.get("top_actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
    }


def render_html(payload: Dict[str, Any], src_core: str, src_actions: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Structural-Evolution</title>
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
      <h2>Civilization Structural-Evolution</h2>
      <div>source: <code>{src_core}</code> / <code>{src_actions}</code> / <code>{src_summary}</code></div>
      <div>phase: <b id="phase"></b> | expected_ci_gain: <b id="ci_gain"></b> | risk: <b id="risk"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="pressure_plot"></div></div>
      <div class="card"><div id="vector_plot"></div></div>
      <div class="card"><div id="actions_plot"></div></div>
      <div class="card"><div id="heatmap_plot"></div></div>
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
const V = S.evolution_vector || {{}};
document.getElementById("phase").textContent = S.evolution_phase || "";
document.getElementById("ci_gain").textContent = Number(S.expected_ci_gain||0).toFixed(4);
document.getElementById("risk").textContent = S.risk_level || "";

Plotly.newPlot("pressure_plot", [{{
  x:["structural_pressure","weak_point_pressure"],
  y:[Number(S.structural_pressure||0), Number(S.weak_point_pressure||0)],
  type:"bar",
  marker:{{color:["#ef4444","#f59e0b"]}}
}}], {{title:"Structural Pressures", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

Plotly.newPlot("vector_plot", [{{
  x:["signal","constraint","delta"],
  y:[Number(V.signal||0), Number(V.constraint||0), Number(V.delta||0)],
  type:"bar",
  marker:{{color:["#2563eb","#16a34a","#7c3aed"]}}
}}], {{title:"Evolution Vector", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

const allActions = []
  .concat(Array.isArray(S.rewire_actions)?S.rewire_actions:[])
  .concat(Array.isArray(S.expand_actions)?S.expand_actions:[])
  .concat(Array.isArray(S.contract_actions)?S.contract_actions:[]);
Plotly.newPlot("actions_plot", [{{
  x:allActions.map(a=>String(a.action||"")),
  y:allActions.map(a=>Number(a.weight||0)),
  type:"bar",
  marker:{{color:"#1f5b8f"}}
}}], {{title:"Evolution Actions"}}, {{responsive:true}});

Plotly.newPlot("heatmap_plot", [{{
  z:[[Number(S.structural_pressure||0), Number(S.weak_point_pressure||0), Number(S.expected_ci_gain||0)]],
  x:["structural_pressure","weak_point_pressure","expected_ci_gain"],
  y:["state"],
  type:"heatmap",
  colorscale:"YlOrRd",
  zmin:0,
  zmax:1
}}], {{title:"Evolution Heatmap"}}, {{responsive:true}});

document.getElementById("top_actions").textContent = JSON.stringify(S.top_actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Structural-Evolution dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_structural_evolution.json")
    parser.add_argument("--actions-json", default="no_stall/research/civilization_structural_evolution_actions.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_structural_evolution_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_structural_evolution_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_structural_evolution_dashboard.json")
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

    print(f"civilization_structural_evolution_dashboard_html={p_html}")
    print(f"civilization_structural_evolution_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
