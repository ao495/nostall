"""Build dashboard for Civilization -> Mini Adapter (49th line)."""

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
        "behavior_phase": str(core.get("behavior_phase", "")),
        "civ_adaptive_coefficient": _safe_float(core.get("civ_adaptive_coefficient"), 0.0),
        "civilization_influence_strength": _safe_float(core.get("civilization_influence_strength"), 0.0),
        "mini_count": int(_safe_float(core.get("mini_count"), 0)),
        "mini_drift_control": _safe_float(core.get("mini_drift_control"), 0.0),
        "mini_action_bias": core.get("mini_action_bias", {}) if isinstance(core.get("mini_action_bias"), dict) else {},
        "mini_xp_gain": _safe_float(core.get("mini_xp_gain"), 0.0),
        "mini_evolution_bias": _safe_float(core.get("mini_evolution_bias"), 0.0),
        "darwin_bias": core.get("darwin_bias", {}) if isinstance(core.get("darwin_bias"), dict) else {},
        "mini_adjustments": core.get("mini_adjustments", []) if isinstance(core.get("mini_adjustments"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-30:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization -> Mini Adapter</title>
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
      <h2>Civilization -> Mini Adapter</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>field_phase: <b id="fp"></b> | behavior_phase: <b id="bp"></b> | CIS: <b id="cis"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="cis_plot"></div></div>
      <div class="card"><div id="bias_plot"></div></div>
      <div class="card"><div id="mini_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card">
        <h3>Darwin Bias</h3>
        <pre id="darwin"></pre>
      </div>
      <div class="card">
        <h3>Summary</h3>
        <pre id="summary"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("fp").textContent = S.field_phase || "";
document.getElementById("bp").textContent = S.behavior_phase || "";
document.getElementById("cis").textContent = Number(S.civilization_influence_strength||0).toFixed(4);

Plotly.newPlot("cis_plot", [{{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.civilization_influence_strength||0),
  gauge:{{
    axis:{{range:[0,1]}},
    bar:{{color:"#1f5b8f"}},
    steps:[
      {{range:[0,0.35], color:"#fde2e2"}},
      {{range:[0.35,0.65], color:"#fff3bf"}},
      {{range:[0.65,1], color:"#d3f9d8"}}
    ]
  }}
}}], {{title:"Civilization Influence Strength"}}, {{responsive:true}});

const B = S.mini_action_bias || {{}};
Plotly.newPlot("bias_plot", [{{
  x:["signal","constraint","delta"],
  y:[Number(B.signal||0), Number(B.constraint||0), Number(B.delta||0)],
  type:"bar",
  marker:{{color:["#2563eb","#16a34a","#7c3aed"]}}
}}], {{title:"Mini Action Bias", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

Plotly.newPlot("mini_plot", [{{
  x:["mini_drift","mini_xp_gain","mini_evolution_bias","civ_adaptive_coefficient"],
  y:[Number(S.mini_drift_control||0), Number(S.mini_xp_gain||0), Number(S.mini_evolution_bias||0), Number(S.civ_adaptive_coefficient||0)],
  type:"bar",
  marker:{{color:["#ef4444","#f59e0b","#1f5b8f","#16a34a"]}}
}}], {{title:"Mini Ecosystem Controls"}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.civilization_influence_strength||0)), type:"scatter", mode:"lines+markers", name:"CIS"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.mini_xp_gain||0)), type:"scatter", mode:"lines+markers", name:"mini_xp_gain"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.mini_evolution_bias||0)), type:"scatter", mode:"lines+markers", name:"mini_evolution_bias"}}
], {{title:"Mini Adaptation Trend"}}, {{responsive:true}});

document.getElementById("darwin").textContent = JSON.stringify(S.darwin_bias || {{}}, null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization -> Mini Adapter dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_mini_adapter.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_mini_adapter_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_mini_adapter_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_mini_adapter_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_mini_adapter_dashboard.json")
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

    print(f"civilization_mini_adapter_dashboard_html={p_html}")
    print(f"civilization_mini_adapter_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
