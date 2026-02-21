"""Build dashboard for Civilization External Constraints (53rd line)."""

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
        "constraint_phase": str(core.get("constraint_phase", "")),
        "constraint_profile": core.get("constraint_profile", {}) if isinstance(core.get("constraint_profile"), dict) else {},
        "constraint_pressure": _safe_float(core.get("constraint_pressure"), 0.0),
        "constraint_resilience": _safe_float(core.get("constraint_resilience"), 0.0),
        "adaptive_constraint_index": _safe_float(core.get("adaptive_constraint_index"), 0.0),
        "external_constraint_tensor": core.get("external_constraint_tensor", {}) if isinstance(core.get("external_constraint_tensor"), dict) else {},
        "civilization_projection": core.get("civilization_projection", {}) if isinstance(core.get("civilization_projection"), dict) else {},
        "mini_projection": core.get("mini_projection", {}) if isinstance(core.get("mini_projection"), dict) else {},
        "darwin_projection": core.get("darwin_projection", {}) if isinstance(core.get("darwin_projection"), dict) else {},
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-40:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall External Constraints</title>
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
      <h2>Civilization External Constraints</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | pressure: <b id="p"></b> | resilience: <b id="r"></b> | ACI: <b id="aci"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="main_plot"></div></div>
      <div class="card"><div id="profile_plot"></div></div>
      <div class="card"><div id="tensor_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><h3>Actions</h3><pre id="actions"></pre></div>
      <div class="card"><h3>Summary</h3><pre id="summary"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.constraint_phase || "";
document.getElementById("p").textContent = Number(S.constraint_pressure||0).toFixed(4);
document.getElementById("r").textContent = Number(S.constraint_resilience||0).toFixed(4);
document.getElementById("aci").textContent = Number(S.adaptive_constraint_index||0).toFixed(4);

Plotly.newPlot("main_plot", [
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.constraint_pressure||0),
    domain:{{x:[0,0.32], y:[0,1]}},
    title:{{text:"Pressure"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.constraint_resilience||0),
    domain:{{x:[0.34,0.66], y:[0,1]}},
    title:{{text:"Resilience"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.adaptive_constraint_index||0),
    domain:{{x:[0.68,1], y:[0,1]}},
    title:{{text:"Adaptive Index"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }}
], {{title:"External Constraint Status"}}, {{responsive:true}});

const CP = S.constraint_profile || {{}};
Plotly.newPlot("profile_plot", [{{
  x:["physical","resource","communication","cognitive","social","noise"],
  y:[
    Number(CP.physical||0), Number(CP.resource||0), Number(CP.communication||0),
    Number(CP.cognitive||0), Number(CP.social||0), Number(CP.noise||0)
  ],
  type:"bar",
  marker:{{color:["#2563eb","#ef4444","#0ea5e9","#22c55e","#f59e0b","#8b5cf6"]}}
}}], {{title:"Constraint Profile"}}, {{responsive:true}});

const T = S.external_constraint_tensor || {{}};
const cols = Array.isArray(T.columns) ? T.columns : ["physical","resource","communication","cognitive","social","noise"];
const civ = T.civ || {{}}, mini = T.mini || {{}}, dar = T.darwin || {{}};
Plotly.newPlot("tensor_plot", [{{
  z: [
    cols.map(k => Number(civ[k]||0)),
    cols.map(k => Number(mini[k]||0)),
    cols.map(k => Number(dar[k]||0))
  ],
  x: cols, y:["civ","mini","darwin"], type:"heatmap", colorscale:"Turbo", zmin:0, zmax:1
}}], {{title:"External Constraint Tensor (ECT)"}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.constraint_pressure||0)), type:"scatter", mode:"lines+markers", name:"pressure"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.constraint_resilience||0)), type:"scatter", mode:"lines+markers", name:"resilience"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.adaptive_constraint_index||0)), type:"scatter", mode:"lines+markers", name:"adaptive"}}
], {{title:"Constraint Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization External Constraints dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_external_constraints.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_external_constraints_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_external_constraints_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_external_constraints_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_external_constraints_dashboard.json")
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

    print(f"civilization_external_constraints_dashboard_html={p_html}")
    print(f"civilization_external_constraints_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
