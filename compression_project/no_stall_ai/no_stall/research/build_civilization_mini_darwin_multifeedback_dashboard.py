"""Build dashboard for Civilization <-> Mini <-> Darwin multi-feedback (50th line)."""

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
    except (OSError, json.JSONDecodeError):
        return {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_payload(core: Dict[str, Any], summary: Dict[str, Any], history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "timestamp": str(core.get("timestamp", "")),
        "field_phase": str(core.get("field_phase", "")),
        "mini_metrics": core.get("mini_metrics", {}) if isinstance(core.get("mini_metrics"), dict) else {},
        "darwin_metrics": core.get("darwin_metrics", {}) if isinstance(core.get("darwin_metrics"), dict) else {},
        "darwin_adaptive_pressure": _safe_float(core.get("darwin_adaptive_pressure"), 0.0),
        "multifeedback_tensor": core.get("multifeedback_tensor", {}) if isinstance(core.get("multifeedback_tensor"), dict) else {},
        "civilization_influence_delta": core.get("civilization_influence_delta", {}) if isinstance(core.get("civilization_influence_delta"), dict) else {},
        "evolution_coupling_index": _safe_float(core.get("evolution_coupling_index"), 0.0),
        "cycle_stability_score": _safe_float(core.get("cycle_stability_score"), 0.0),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-30:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization ⇆ Mini ⇆ Darwin</title>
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
      <h2>Civilization ⇆ Mini ⇆ Darwin Multi-Feedback</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | ECI: <b id="eci"></b> | stability: <b id="stb"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="eci_plot"></div></div>
      <div class="card"><div id="tensor_plot"></div></div>
      <div class="card"><div id="delta_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card">
        <h3>Actions</h3>
        <pre id="actions"></pre>
      </div>
      <div class="card">
        <h3>Summary</h3>
        <pre id="summary"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.field_phase || "";
document.getElementById("eci").textContent = Number(S.evolution_coupling_index||0).toFixed(4);
document.getElementById("stb").textContent = Number(S.cycle_stability_score||0).toFixed(4);

Plotly.newPlot("eci_plot", [
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.evolution_coupling_index||0),
    domain:{{x:[0,0.48], y:[0,1]}},
    title:{{text:"ECI"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.cycle_stability_score||0),
    domain:{{x:[0.52,1], y:[0,1]}},
    title:{{text:"Cycle Stability"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }}
], {{title:"Coupling / Stability"}}, {{responsive:true}});

const T = S.multifeedback_tensor || {{}};
const z = [
  [Number(T.civ_to_civ||0), Number(T.civ_to_mini||0), Number(T.civ_to_darwin||0)],
  [Number(T.mini_to_civ||0), Number(T.mini_to_mini||0), Number(T.mini_to_darwin||0)],
  [Number(T.darwin_to_civ||0), Number(T.darwin_to_mini||0), Number(T.darwin_to_darwin||0)]
];
Plotly.newPlot("tensor_plot", [{{
  z:z, x:["to_civ","to_mini","to_darwin"], y:["civ","mini","darwin"],
  type:"heatmap", colorscale:"Viridis", zmin:0, zmax:1
}}], {{title:"Multi-Feedback Tensor"}}, {{responsive:true}});

const D = S.civilization_influence_delta || {{}};
Plotly.newPlot("delta_plot", [{{
  x:["coherence","evolution_velocity","ci","entropy"],
  y:[Number(D.coherence||0), Number(D.evolution_velocity||0), Number(D.ci||0), Number(D.entropy||0)],
  type:"bar",
  marker:{{color:["#16a34a","#2563eb","#f59e0b","#ef4444"]}}
}}], {{title:"Civilization Influence Delta", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.evolution_coupling_index||0)), type:"scatter", mode:"lines+markers", name:"ECI"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.cycle_stability_score||0)), type:"scatter", mode:"lines+markers", name:"stability"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.mini_coherence_score||0)), type:"scatter", mode:"lines+markers", name:"mini_coherence"}}
], {{title:"Multi-Feedback Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization ⇆ Mini ⇆ Darwin dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_multifeedback.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_multifeedback_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_multifeedback_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_mini_darwin_multifeedback_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_mini_darwin_multifeedback_dashboard.json")
    args = parser.parse_args()

    core = _read_json(Path(args.core_json))
    summary = _read_json(Path(args.summary_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(core, summary, history_rows)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.core_json, args.summary_json, args.history_jsonl), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_mini_darwin_multifeedback_dashboard_html={p_html}")
    print(f"civilization_mini_darwin_multifeedback_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
