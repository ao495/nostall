"""Build dashboard for Civilization Policy-Orchestrator."""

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


def build_payload(orchestrator: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "policy_phase": str(orchestrator.get("policy_phase", "")),
        "policy_window": int(_safe_float(orchestrator.get("policy_window"), 0.0)),
        "global_directives": orchestrator.get("global_directives", {}) if isinstance(orchestrator.get("global_directives"), dict) else {},
        "propagated": orchestrator.get("propagated", {}) if isinstance(orchestrator.get("propagated"), dict) else {},
        "summary": orchestrator.get("summary", {}) if isinstance(orchestrator.get("summary"), dict) else {},
        "timestamp": str(orchestrator.get("timestamp", "")),
    }


def render_html(payload: Dict[str, Any], src_out: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Policy-Orchestrator</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    ul {{ margin:8px 0 0 16px; }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Policy-Orchestrator</h2>
      <div>source: <code>{src_out}</code> / <code>{src_summary}</code></div>
      <div>phase: <b id="phase"></b> | window: <b id="window"></b> | risk: <b id="risk"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="steering_plot"></div></div>
      <div class="card"><div id="generation_plot"></div></div>
      <div class="card"><div id="impact_plot"></div></div>
      <div class="card">
        <h3>Warnings</h3>
        <ul id="warnings"></ul>
      </div>
      <div class="card">
        <h3>Propagation (Raw)</h3>
        <pre id="propagation"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const G = S.global_directives || {{}};
const SUM = S.summary || {{}};
document.getElementById("phase").textContent = S.policy_phase || "";
document.getElementById("window").textContent = String(S.policy_window || 0);
document.getElementById("risk").textContent = SUM.policy_risk_level || "";

const mix = G.insight_mix || {{}};
Plotly.newPlot("mix_plot", [{{
  labels:["priority","novelty","repair"],
  values:[Number(mix.priority||0), Number(mix.novelty||0), Number(mix.repair||0)],
  type:"pie"
}}], {{ title:"Global Insight Mix Directive" }}, {{responsive:true}});

const st = G.steering || {{}};
Plotly.newPlot("steering_plot", [{{
  x:["signal","constraint","delta"],
  y:[Number(st.signal||0), Number(st.constraint||0), Number(st.delta||0)],
  type:"bar",
  marker:{{color:["#2563eb","#16a34a","#d97706"]}}
}}], {{ title:"Global Steering Directive", yaxis:{{range:[-1,1]}} }}, {{responsive:true}});

Plotly.newPlot("generation_plot", [{{
  x:["generation_target","risk_limit","cohesion_target"],
  y:[Number(G.generation_target||0), Number(G.risk_limit||0), Number(G.cohesion_target||0)],
  type:"bar",
  marker:{{color:["#1f5b8f","#ef4444","#22c55e"]}}
}}], {{ title:"Generation / Safety Targets" }}, {{responsive:true}});

Plotly.newPlot("impact_plot", [{{
  x:["expected_ci_shift","expected_cohesion_gain","policy_consistency","risk_margin"],
  y:[
    Number(SUM.expected_ci_shift||0),
    Number(SUM.expected_cohesion_gain||0),
    Number((SUM.stability||{{}}).policy_consistency||0),
    Number((SUM.stability||{{}}).risk_margin||0)
  ],
  type:"bar",
  marker:{{color:["#6366f1","#22c55e","#3b82f6","#ef4444"]}}
}}], {{ title:"Expected Impact / Stability", yaxis:{{range:[-1,1]}} }}, {{responsive:true}});

for (const w of (Array.isArray(SUM.warnings) ? SUM.warnings : [])) {{
  const li = document.createElement("li");
  li.textContent = w;
  document.getElementById("warnings").appendChild(li);
}}
document.getElementById("propagation").textContent = JSON.stringify(S.propagated || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Policy-Orchestrator dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_policy_orchestrator.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_policy_orchestrator_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_policy_orchestrator_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_policy_orchestrator_dashboard.json")
    args = parser.parse_args()

    out = _read_json(Path(args.output_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_payload(out, summary)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.output_json, args.summary_json), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_policy_orchestrator_dashboard_html={p_html}")
    print(f"civilization_policy_orchestrator_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
