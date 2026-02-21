"""Build dashboard for Civilization Clade Interaction -> Evolution (63rd line)."""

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
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                rows.append(obj)
    return rows


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def build_payload(core: Dict[str, Any], summary: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    rebalance = core.get("clade_role_rebalance_vector", {})
    if not isinstance(rebalance, dict):
        rebalance = {}
    return {
        "timestamp": str(core.get("timestamp", "")),
        "interaction_evolution_phase": str(core.get("interaction_evolution_phase", "")),
        "evolutionary_pressure_index": _safe_float(core.get("evolutionary_pressure_index"), 0.0),
        "adaptive_evolution_boost": _safe_float(core.get("adaptive_evolution_boost"), 0.0),
        "internal_adaptation_shift": _safe_float(core.get("internal_adaptation_shift"), 0.0),
        "environment_evolution_shift": _safe_float(core.get("environment_evolution_shift"), 0.0),
        "clade_role_rebalance_vector": rebalance,
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "top_action": str(core.get("top_action", "")),
        "summary": summary if isinstance(summary, dict) else {},
        "history": history[-40:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    html = """<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Clade Interaction Evolution</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body { margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f7f8fb; color:#1f2937; }
    .wrap { max-width:1320px; margin:20px auto; padding:0 16px 20px; }
    .card { background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }
    .grid { display:grid; grid-template-columns:1fr; gap:12px; }
    @media (min-width:960px) { .grid { grid-template-columns:1fr 1fr; } }
    pre { white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Clade Interaction -> Evolution</h2>
      <div>source: <code>__SRC_CORE__</code> / <code>__SRC_SUMMARY__</code> / <code>__SRC_HISTORY__</code></div>
      <div>phase: <b id="phase"></b> | top_action: <b id="top"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="gauge_plot"></div></div>
      <div class="card"><div id="shift_plot"></div></div>
      <div class="card"><div id="radar_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><h3>Actions</h3><pre id="actions"></pre></div>
      <div class="card"><h3>Summary</h3><pre id="summary"></pre></div>
    </div>
  </div>
<script>
const S = __DATA__;
document.getElementById("phase").textContent = S.interaction_evolution_phase || "";
document.getElementById("top").textContent = S.top_action || "";

Plotly.newPlot("gauge_plot", [
  {
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.evolutionary_pressure_index||0),
    title:{text:"Evolutionary Pressure Index"},
    gauge:{axis:{range:[0,1]}, bar:{color:"#2563eb"}}
  }
], {margin:{t:40,r:20,b:20,l:20}}, {responsive:true});

Plotly.newPlot("shift_plot", [{
  type:"bar",
  x:["adaptive_boost","internal_shift","environment_shift"],
  y:[
    Number(S.adaptive_evolution_boost||0),
    Number(S.internal_adaptation_shift||0),
    Number(S.environment_evolution_shift||0)
  ],
  marker:{color:["#ef4444","#10b981","#f59e0b"]}
}], {title:"Pressure Distribution Shift", yaxis:{range:[0,1]}}, {responsive:true});

const R = (S.clade_role_rebalance_vector || {});
const A = R.aggregate_vector || {};
Plotly.newPlot("radar_plot", [{
  type:"scatterpolar",
  r:[
    Number(A.exploration_drive||0),
    Number(A.resource_concentration||0),
    Number(A.defensive_coherence||0),
    Number(A.mutation_openness||0)
  ],
  theta:["exploration","resource","defensive","mutation"],
  fill:"toself"
}], {title:"Clade Role Rebalance (Aggregate)", polar:{radialaxis:{range:[0,1]}}}, {responsive:true});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.evolutionary_pressure_index||0)), type:"scatter", mode:"lines+markers", name:"pressure"},
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.adaptive_evolution_boost||0)), type:"scatter", mode:"lines+markers", name:"adaptive"},
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.internal_adaptation_shift||0)), type:"scatter", mode:"lines+markers", name:"internal"},
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.environment_evolution_shift||0)), type:"scatter", mode:"lines+markers", name:"environment"}
], {title:"Interaction-Evolution Trend"}, {responsive:true});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {}, null, 2);
</script>
</body></html>"""
    return (
        html.replace("__SRC_CORE__", src_core)
        .replace("__SRC_SUMMARY__", src_summary)
        .replace("__SRC_HISTORY__", src_history)
        .replace("__DATA__", data)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build dashboard for Clade Interaction -> Evolution.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_clade_interaction_evolution.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_interaction_evolution_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_interaction_evolution_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_clade_interaction_evolution_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_clade_interaction_evolution_dashboard.json")
    args = parser.parse_args()

    core = _read_json(Path(args.core_json))
    summary = _read_json(Path(args.summary_json))
    history = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(core, summary, history)

    output_html = Path(args.output_html)
    output_json = Path(args.output_dashboard_json)
    output_html.parent.mkdir(parents=True, exist_ok=True)
    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_html.write_text(render_html(payload, args.core_json, args.summary_json, args.history_jsonl), encoding="utf-8")
    output_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_clade_interaction_evolution_dashboard_html={output_html}")
    print(f"civilization_clade_interaction_evolution_dashboard_json={output_json}")


if __name__ == "__main__":
    main()

