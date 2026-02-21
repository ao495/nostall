"""Build dashboard for Civilization Internal Adaptation (54th line)."""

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
        "internal_adaptation_phase": str(core.get("internal_adaptation_phase", "")),
        "internal_adaptation_index": _safe_float(core.get("internal_adaptation_index"), 0.0),
        "constraint_absorption_curve": core.get("constraint_absorption_curve", {}) if isinstance(core.get("constraint_absorption_curve"), dict) else {},
        "internal_stability_map": core.get("internal_stability_map", {}) if isinstance(core.get("internal_stability_map"), dict) else {},
        "internal_shift_vector": core.get("internal_shift_vector", {}) if isinstance(core.get("internal_shift_vector"), dict) else {},
        "behavior_vector_before": core.get("behavior_vector_before", {}) if isinstance(core.get("behavior_vector_before"), dict) else {},
        "behavior_vector_after": core.get("behavior_vector_after", {}) if isinstance(core.get("behavior_vector_after"), dict) else {},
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
  <title>NoStall Internal Adaptation</title>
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
      <h2>Civilization Internal Adaptation</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | IAI: <b id="iai"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="iai_plot"></div></div>
      <div class="card"><div id="stability_plot"></div></div>
      <div class="card"><div id="absorption_plot"></div></div>
      <div class="card"><div id="behavior_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><h3>Actions</h3><pre id="actions"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.internal_adaptation_phase || "";
document.getElementById("iai").textContent = Number(S.internal_adaptation_index||0).toFixed(4);

Plotly.newPlot("iai_plot", [{{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.internal_adaptation_index||0),
  title:{{text:"Internal Adaptation Index (IAI)"}},
  gauge:{{axis:{{range:[0,1]}}}}
}}], {{title:"Internal Adaptation"}}, {{responsive:true}});

const M = S.internal_stability_map || {{}};
Plotly.newPlot("stability_plot", [{{
  x:["coherence_before","coherence_after","tension_before","tension_after","field_before","field_after"],
  y:[
    Number(M.coherence_before||0), Number(M.coherence_after||0),
    Number(M.tension_before||0), Number(M.tension_after||0),
    Number(M.field_strength_before||0), Number(M.field_strength_after||0)
  ],
  type:"bar",
  marker:{{color:["#2563eb","#16a34a","#ef4444","#f59e0b","#8b5cf6","#0ea5e9"]}}
}}], {{title:"Internal Stability Map"}}, {{responsive:true}});

const A = S.constraint_absorption_curve || {{}};
Plotly.newPlot("absorption_plot", [{{
  x:["resource_absorption","communication_absorption","noise_absorption"],
  y:[Number(A.resource_absorption||0), Number(A.communication_absorption||0), Number(A.noise_absorption||0)],
  type:"bar",
  marker:{{color:["#f59e0b","#2563eb","#8b5cf6"]}}
}}], {{title:"Constraint Absorption Curve"}}, {{responsive:true}});

const B0 = S.behavior_vector_before || {{}};
const B1 = S.behavior_vector_after || {{}};
Plotly.newPlot("behavior_plot", [
  {{x:["signal","constraint","delta"], y:[Number(B0.signal||0), Number(B0.constraint||0), Number(B0.delta||0)], type:"scatter", mode:"lines+markers", name:"before"}},
  {{x:["signal","constraint","delta"], y:[Number(B1.signal||0), Number(B1.constraint||0), Number(B1.delta||0)], type:"scatter", mode:"lines+markers", name:"after"}}
], {{title:"Behavior Vector Adaptation", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.internal_adaptation_index||0)), type:"scatter", mode:"lines+markers", name:"IAI"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.coherence_after||0)), type:"scatter", mode:"lines+markers", name:"coherence_after"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.tension_after||0)), type:"scatter", mode:"lines+markers", name:"tension_after"}}
], {{title:"Internal Adaptation Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Internal Adaptation dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_internal_adaptation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_internal_adaptation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_internal_adaptation_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_internal_adaptation_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_internal_adaptation_dashboard.json")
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

    print(f"civilization_internal_adaptation_dashboard_html={p_html}")
    print(f"civilization_internal_adaptation_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
