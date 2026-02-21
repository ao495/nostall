"""Build dashboard for Civilization Structural-Field (46th line)."""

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
    hist = history_rows[-30:]
    return {
        "timestamp": str(core.get("timestamp", "")),
        "field_strength": round(_safe_float(core.get("field_strength"), 0.0), 4),
        "pressure_field": core.get("pressure_field", {}) if isinstance(core.get("pressure_field"), dict) else {},
        "cohesion_field": core.get("cohesion_field", {}) if isinstance(core.get("cohesion_field"), dict) else {},
        "potential_field": core.get("potential_field", {}) if isinstance(core.get("potential_field"), dict) else {},
        "tension_tensor": core.get("tension_tensor", {}) if isinstance(core.get("tension_tensor"), dict) else {},
        "tension_tensor_norm": round(_safe_float(core.get("tension_tensor_norm"), 0.0), 4),
        "field_phase": str(core.get("field_phase", "Collapse")),
        "field_actions": core.get("field_actions", []) if isinstance(core.get("field_actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": hist,
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Structural-Field</title>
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
      <h2>Civilization Structural-Field</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | field_strength: <b id="f"></b> | tension_norm: <b id="tn"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="strength_plot"></div></div>
      <div class="card"><div id="field_map_plot"></div></div>
      <div class="card"><div id="tensor_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card">
        <h3>Field Actions</h3>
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
document.getElementById("f").textContent = Number(S.field_strength||0).toFixed(4);
document.getElementById("tn").textContent = Number(S.tension_tensor_norm||0).toFixed(4);

Plotly.newPlot("strength_plot", [{{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.field_strength||0),
  gauge:{{
    axis:{{range:[0,1]}},
    bar:{{color:"#1f5b8f"}},
    steps:[
      {{range:[0,0.35], color:"#d3f9d8"}},
      {{range:[0.35,0.65], color:"#fff3bf"}},
      {{range:[0.65,1], color:"#fde2e2"}}
    ]
  }}
}}], {{title:"Field Strength"}}, {{responsive:true}});

const p = S.pressure_field || {{}};
const c = S.cohesion_field || {{}};
const pot = S.potential_field || {{}};
Plotly.newPlot("field_map_plot", [
  {{x:Object.keys(p), y:Object.values(p).map(v=>Number(v||0)), type:"bar", name:"Pressure"}},
  {{x:Object.keys(c), y:Object.values(c).map(v=>Number(v||0)), type:"bar", name:"Cohesion"}},
  {{x:Object.keys(pot), y:Object.values(pot).map(v=>Number(v||0)), type:"bar", name:"Potential"}}
], {{title:"Pressure / Cohesion / Potential", barmode:"group"}}, {{responsive:true}});

const T = S.tension_tensor || {{}};
const labels = ["x","y","z"];
const tensorZ = [
  [Number(T.xx||0), Number(T.xy||0), Number(T.xz||0)],
  [Number(T.yx||0), Number(T.yy||0), Number(T.yz||0)],
  [Number(T.zx||0), Number(T.zy||0), Number(T.zz||0)]
];
Plotly.newPlot("tensor_plot", [{{
  z:tensorZ, x:labels, y:labels, type:"heatmap", colorscale:"RdBu", zmid:0
}}], {{title:"Tension Tensor Heatmap"}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.field_strength||0)), type:"scatter", mode:"lines+markers", name:"field_strength"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.tension_tensor_norm||0)), type:"scatter", mode:"lines+markers", name:"tension_norm"}}
], {{title:"Field Evolution Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.field_actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Structural-Field dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_structural_field.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_structural_field_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_structural_field_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_structural_field_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_structural_field_dashboard.json")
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

    print(f"civilization_structural_field_dashboard_html={p_html}")
    print(f"civilization_structural_field_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
