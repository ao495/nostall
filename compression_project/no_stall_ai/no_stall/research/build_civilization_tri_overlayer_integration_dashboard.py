"""Build dashboard for Civilization Tri-Overlayer Integration (67th line)."""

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


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def build_payload(core: Dict[str, Any], summary: Dict[str, Any], history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    civ = core.get("civilization_projection", {})
    mini = core.get("mini_projection", {})
    darwin = core.get("darwin_projection", {})
    uf = core.get("unified_field", {})
    if not isinstance(civ, dict):
        civ = {}
    if not isinstance(mini, dict):
        mini = {}
    if not isinstance(darwin, dict):
        darwin = {}
    if not isinstance(uf, dict):
        uf = {}
    return {
        "timestamp": str(core.get("timestamp", "")),
        "tri_overlayer_phase": str(core.get("tri_overlayer_phase", "")),
        "tri_coupling_index": _safe_float(core.get("tri_coupling_index"), 0.0),
        "unified_field": uf,
        "civilization_projection": civ,
        "mini_projection": mini,
        "darwin_projection": darwin,
        "top_action": str(core.get("top_action", "")),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-40:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    html = """<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Tri-Overlayer Integration</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body { margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f9fd; color:#1f2937; }
    .wrap { max-width:1320px; margin:20px auto; padding:0 16px 20px; }
    .card { background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }
    .grid { display:grid; grid-template-columns:1fr; gap:12px; }
    @media (min-width:960px) { .grid { grid-template-columns:1fr 1fr; } }
    pre { white-space: pre-wrap; background:#f3f4f6; border-radius:8px; padding:8px; }
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Tri-Layer Overlayer Integration</h2>
      <div>source: <code>__SRC_CORE__</code> / <code>__SRC_SUMMARY__</code> / <code>__SRC_HISTORY__</code></div>
      <div>phase: <b id="phase"></b> | top_action: <b id="top"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="coupling_gauge"></div></div>
      <div class="card"><div id="uf_radar"></div></div>
      <div class="card"><div id="layer_bar"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><h3>Actions</h3><pre id="actions"></pre></div>
      <div class="card"><h3>Summary</h3><pre id="summary"></pre></div>
    </div>
  </div>
<script>
const S = __DATA__;
document.getElementById("phase").textContent = S.tri_overlayer_phase || "";
document.getElementById("top").textContent = S.top_action || "";

Plotly.newPlot("coupling_gauge", [{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.tri_coupling_index||0),
  title:{text:"Tri Coupling Index"},
  gauge:{axis:{range:[0,1]}, bar:{color:"#2563eb"}}
}], {margin:{t:40,r:20,b:20,l:20}}, {responsive:true});

const U = S.unified_field || {};
Plotly.newPlot("uf_radar", [{
  type:"scatterpolar",
  r:[
    Number(U.resource_axis||0),
    Number(U.exploration_axis||0),
    Number(U.stability_axis||0),
    Number(U.diversification_axis||0)
  ],
  theta:["resource","exploration","stability","diversification"],
  fill:"toself"
}], {title:"Unified Field"}, {responsive:true});

const C = S.civilization_projection || {};
const M = S.mini_projection || {};
const D = S.darwin_projection || {};
const civShift = C.specialization_bias || 0;
const miniBias = (() => {
  const b = M.mini_behavior_bias || {};
  const vals = [Number(b.resource_axis||0), Number(b.exploration_axis||0), Number(b.stability_axis||0), Number(b.diversification_axis||0)];
  return vals.reduce((a,v)=>a+v,0) / (vals.length || 1);
})();
const darwinPressure = Number(D.darwin_selection_pressure||0) / 2.0;
Plotly.newPlot("layer_bar", [{
  type:"bar",
  x:["civilization","mini","darwin"],
  y:[Number(civShift||0), Number(miniBias||0), Number(darwinPressure||0)],
  marker:{color:["#ef4444","#10b981","#f59e0b"]}
}], {title:"Tri-Layer Projection Strength", yaxis:{range:[0,1]}}, {responsive:true});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.tri_coupling_index||0)), type:"scatter", mode:"lines+markers", name:"tri_coupling"},
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.field_norm||0)), type:"scatter", mode:"lines+markers", name:"field_norm"},
  {x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.specialization_shift||0)), type:"scatter", mode:"lines+markers", name:"specialization_shift"}
], {title:"Integration Trend"}, {responsive:true});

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
    parser = argparse.ArgumentParser(description="Build Tri-Overlayer Integration dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_tri_overlayer_integration.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_tri_overlayer_integration_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_tri_overlayer_integration_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_tri_overlayer_integration_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_tri_overlayer_integration_dashboard.json")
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

    print(f"civilization_tri_overlayer_integration_dashboard_html={p_html}")
    print(f"civilization_tri_overlayer_integration_dashboard_json={p_json}")


if __name__ == "__main__":
    main()

