"""Build dashboard for Civilization Structural-Intelligence (43rd line)."""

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


def build_payload(core: Dict[str, Any], actions: Dict[str, Any], summary: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "timestamp": str(core.get("timestamp", "")),
        "structural_score": round(_safe_float(core.get("structural_score"), 0.0), 4),
        "structure_pattern": str(core.get("structure_pattern", "")),
        "weak_points": core.get("weak_points", []) if isinstance(core.get("weak_points"), list) else [],
        "metrics": {
            "mesh_density": _safe_float(core.get("mesh_density"), 0.0),
            "causal_entropy": _safe_float(core.get("causal_entropy"), 0.0),
            "causal_integrity": _safe_float(core.get("causal_integrity"), 0.0),
            "alignment_consistency": _safe_float(core.get("alignment_consistency"), 0.0),
            "dynamical_balance": _safe_float(core.get("dynamical_balance"), 0.0),
            "decision_stability": _safe_float(core.get("decision_stability"), 0.0),
        },
        "expected_ci_gain": round(_safe_float(core.get("expected_ci_gain"), 0.0), 4),
        "generation_shift_suggestion": round(_safe_float(core.get("generation_shift_suggestion"), 0.0), 4),
        "action_plan": actions.get("action_plan", []) if isinstance(actions.get("action_plan"), list) else [],
        "top_3_actions": actions.get("top_3_actions", []) if isinstance(actions.get("top_3_actions"), list) else [],
        "history_tail": history[-30:],
        "summary": summary if isinstance(summary, dict) else {},
    }


def render_html(payload: Dict[str, Any], src_core: str, src_actions: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Structural-Intelligence</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1320px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    ul {{ margin:8px 0 0 16px; }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Structural-Intelligence</h2>
      <div>source: <code>{src_core}</code> / <code>{src_actions}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>pattern: <b id="pattern"></b> | score: <b id="score"></b> | expected_ci_gain: <b id="ci_gain"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="score_gauge"></div></div>
      <div class="card"><div id="metrics_plot"></div></div>
      <div class="card"><div id="actions_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card">
        <h3>Weak Points</h3>
        <ul id="weak_points"></ul>
      </div>
      <div class="card">
        <h3>Top Actions</h3>
        <pre id="top_actions"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const M = S.metrics || {{}};
document.getElementById("pattern").textContent = S.structure_pattern || "";
document.getElementById("score").textContent = Number(S.structural_score||0).toFixed(4);
document.getElementById("ci_gain").textContent = Number(S.expected_ci_gain||0).toFixed(4);

Plotly.newPlot("score_gauge", [{{
  type:"indicator", mode:"gauge+number", value:Number(S.structural_score||0),
  number:{{valueformat:".4f"}},
  gauge:{{axis:{{range:[0,1]}}, bar:{{color:"#2563eb"}}}},
  title:{{text:"Structural Score"}}
}}], {{margin:{{l:20,r:20,t:40,b:20}}}}, {{responsive:true}});

Plotly.newPlot("metrics_plot", [{{
  x:["mesh_density","causal_entropy","causal_integrity","alignment_consistency","dynamical_balance","decision_stability"],
  y:[
    Number(M.mesh_density||0), Number(M.causal_entropy||0), Number(M.causal_integrity||0),
    Number(M.alignment_consistency||0), Number(M.dynamical_balance||0), Number(M.decision_stability||0)
  ],
  type:"bar",
  marker:{{color:["#0ea5e9","#ef4444","#16a34a","#2563eb","#f59e0b","#7c3aed"]}}
}}], {{title:"Structure Metrics", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const A = Array.isArray(S.action_plan) ? S.action_plan.slice(0, 10) : [];
Plotly.newPlot("actions_plot", [{{
  x:A.map(a=>String(a.action||"")),
  y:A.map(a=>Number(a.weight||0)),
  type:"bar",
  marker:{{color:"#1f5b8f"}}
}}], {{title:"Action Plan Priority"}}, {{responsive:true}});

const H = Array.isArray(S.history_tail) ? S.history_tail : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.structural_score||0)), type:"scatter", mode:"lines+markers", name:"structural_score"}},
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.expected_ci_gain||0)), type:"scatter", mode:"lines+markers", name:"expected_ci_gain"}}
], {{title:"Structural Trend (last 30)"}}, {{responsive:true}});

for (const w of (Array.isArray(S.weak_points) ? S.weak_points : [])) {{
  const li = document.createElement("li");
  li.textContent = w;
  document.getElementById("weak_points").appendChild(li);
}}
document.getElementById("top_actions").textContent = JSON.stringify(S.top_3_actions || [], null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Structural-Intelligence dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_structural_intelligence.json")
    parser.add_argument("--actions-json", default="no_stall/research/civilization_structural_intelligence_actions.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_structural_intelligence_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_structural_intelligence_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_structural_intelligence_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_structural_intelligence_dashboard.json")
    args = parser.parse_args()

    core = _read_json(Path(args.core_json))
    actions = _read_json(Path(args.actions_json))
    summary = _read_json(Path(args.summary_json))
    history = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(core, actions, summary, history)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(
        render_html(payload, args.core_json, args.actions_json, args.summary_json, args.history_jsonl),
        encoding="utf-8",
    )
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_structural_intelligence_dashboard_html={p_html}")
    print(f"civilization_structural_intelligence_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
