"""Build dashboard for Civilization Behavioral-Dynamics (47th line)."""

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


def build_payload(core: Dict[str, Any], actions: Dict[str, Any], summary: Dict[str, Any], history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    hist = history_rows[-30:]
    return {
        "timestamp": str(core.get("timestamp", "")),
        "behavior_phase": str(core.get("behavior_phase", "Stabilize")),
        "field_phase": str(core.get("field_phase", "")),
        "weights": core.get("weights", {}) if isinstance(core.get("weights"), dict) else {},
        "behavior_vector": core.get("behavior_vector", {}) if isinstance(core.get("behavior_vector"), dict) else {},
        "behavior_strength": round(_safe_float(core.get("behavior_strength"), 0.0), 4),
        "expected_ci_gain": round(_safe_float(core.get("expected_ci_gain"), 0.0), 4),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "top_actions": actions.get("top_actions", []) if isinstance(actions.get("top_actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": hist,
    }


def render_html(payload: Dict[str, Any], src_core: str, src_actions: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Behavioral-Dynamics</title>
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
      <h2>Civilization Behavioral-Dynamics</h2>
      <div>source: <code>{src_core}</code> / <code>{src_actions}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>behavior_phase: <b id="phase"></b> | field_phase: <b id="fphase"></b> | expected_ci_gain: <b id="ci"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="strength_plot"></div></div>
      <div class="card"><div id="vector_plot"></div></div>
      <div class="card"><div id="weights_plot"></div></div>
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
document.getElementById("phase").textContent = S.behavior_phase || "";
document.getElementById("fphase").textContent = S.field_phase || "";
document.getElementById("ci").textContent = Number(S.expected_ci_gain||0).toFixed(4);

Plotly.newPlot("strength_plot", [{{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.behavior_strength||0),
  gauge:{{
    axis:{{range:[0,1]}},
    bar:{{color:"#1f5b8f"}},
    steps:[
      {{range:[0,0.35], color:"#fde2e2"}},
      {{range:[0.35,0.65], color:"#fff3bf"}},
      {{range:[0.65,1], color:"#d3f9d8"}}
    ]
  }}
}}], {{title:"Behavior Strength"}}, {{responsive:true}});

const V = S.behavior_vector || {{}};
Plotly.newPlot("vector_plot", [{{
  x:["signal","constraint","delta"],
  y:[Number(V.signal||0), Number(V.constraint||0), Number(V.delta||0)],
  type:"bar",
  marker:{{color:["#2563eb","#16a34a","#7c3aed"]}}
}}], {{title:"Behavior Vector", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

const W = S.weights || {{}};
Plotly.newPlot("weights_plot", [{{
  x:["alpha","beta","gamma"],
  y:[Number(W.alpha||0), Number(W.beta||0), Number(W.gamma||0)],
  type:"bar",
  marker:{{color:["#ef4444","#f59e0b","#1f5b8f"]}}
}}], {{title:"Vector Weights", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.behavior_strength||0)), type:"scatter", mode:"lines+markers", name:"behavior_strength"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.expected_ci_gain||0)), type:"scatter", mode:"lines+markers", name:"expected_ci_gain"}}
], {{title:"Behavior Dynamics Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.top_actions || S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Behavioral-Dynamics dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_behavioral_dynamics.json")
    parser.add_argument("--actions-json", default="no_stall/research/civilization_behavioral_dynamics_actions.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_behavioral_dynamics_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_behavioral_dynamics_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_behavioral_dynamics_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_behavioral_dynamics_dashboard.json")
    args = parser.parse_args()

    core = _read_json(Path(args.core_json))
    actions = _read_json(Path(args.actions_json))
    summary = _read_json(Path(args.summary_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(core, actions, summary, history_rows)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.core_json, args.actions_json, args.summary_json, args.history_jsonl), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_behavioral_dynamics_dashboard_html={p_html}")
    print(f"civilization_behavioral_dynamics_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
