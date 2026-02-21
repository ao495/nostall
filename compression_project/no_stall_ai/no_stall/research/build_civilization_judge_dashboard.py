"""Build dashboard for Civilization Judge Layer."""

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


def build_payload(output: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "judge_level": output.get("judge_level", {}) if isinstance(output.get("judge_level"), dict) else {},
        "judge_score": round(_safe_float(output.get("judge_score"), 0.0), 4),
        "nonlinear": bool(output.get("nonlinear", False)),
        "phase_prediction": output.get("phase_prediction", {}) if isinstance(output.get("phase_prediction"), dict) else {},
        "feedback_vector": output.get("feedback_vector", {}) if isinstance(output.get("feedback_vector"), dict) else {},
        "risk_factors": output.get("risk_factors", []) if isinstance(output.get("risk_factors"), list) else [],
        "improvement_factors": output.get("improvement_factors", []) if isinstance(output.get("improvement_factors"), list) else [],
        "metrics": output.get("metrics", {}) if isinstance(output.get("metrics"), dict) else {},
        "timestamp": str(output.get("timestamp", "")),
    }


def render_html(payload: Dict[str, Any], src_output: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Judge</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    ul {{ margin:8px 0 0 16px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Judge Layer</h2>
      <div>source: <code>{src_output}</code> / <code>{src_summary}</code></div>
      <div>level: <b id="judge_level"></b> | score: <b id="judge_score"></b> | nonlinear: <b id="nonlinear"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="score_plot"></div></div>
      <div class="card"><div id="phase_plot"></div></div>
      <div class="card"><div id="metrics_plot"></div></div>
      <div class="card"><div id="feedback_plot"></div></div>
      <div class="card">
        <h3>Risk Factors</h3>
        <ul id="risks"></ul>
      </div>
      <div class="card">
        <h3>Improvement Factors</h3>
        <ul id="improvements"></ul>
      </div>
    </div>
  </div>
<script>
const S = {data};
const JL = S.judge_level || {{}};
document.getElementById("judge_level").textContent = `${{JL.name || ""}} (${{JL.level || 0}})`;
document.getElementById("judge_score").textContent = Number(S.judge_score || 0).toFixed(4);
document.getElementById("nonlinear").textContent = String(Boolean(S.nonlinear));

Plotly.newPlot("score_plot", [{{
  type: "indicator",
  mode: "gauge+number",
  value: Number(S.judge_score || 0),
  number: {{ valueformat: ".4f" }},
  gauge: {{
    axis: {{ range: [0,1] }},
    bar: {{ color: "#1f5b8f" }}
  }},
  title: {{ text: "Judge Score" }}
}}], {{ margin: {{ l: 20, r: 20, t: 40, b: 20 }} }}, {{ responsive: true }});

const pred = S.phase_prediction || {{}};
const next3 = (pred.next_3 || {{}});
const phases = Array.isArray(next3.next_3_phases) ? next3.next_3_phases : [];
const ciVals = Array.isArray(next3.next_3_ci) ? next3.next_3_ci : [];
Plotly.newPlot("phase_plot", [{{
  x: [1,2,3],
  y: ciVals,
  type: "scatter",
  mode: "lines+markers+text",
  text: phases,
  textposition: "top center"
}}], {{ title: "Phase Prediction (next 3)", yaxis: {{ range: [0,1] }} }}, {{ responsive: true }});

const M = S.metrics || {{}};
Plotly.newPlot("metrics_plot", [{{
  x:["ci","tension","cohesion","entropy","flow","drift_instability","decline_risk","growth_prob","nav_align"],
  y:[
    Number(M.ci||0), Number(M.tension||0), Number(M.cohesion||0), Number(M.entropy||0),
    Number(M.flow_rate||0), Number(M.drift_instability||0), Number(M.decline_risk||0),
    Number(M.growth_probability||0), Number(M.navigation_alignment||0)
  ],
  type:"bar",
  marker:{{color:"#2563eb"}}
}}], {{ title:"Metrics Overview", yaxis:{{range:[0,1]}} }}, {{ responsive: true }});

const F = S.feedback_vector || {{}};
const mixAdj = F.mix_adjust || {{}};
const stAdj = F.steering_adjust || {{}};
Plotly.newPlot("feedback_plot", [
  {{
    x:["priority","novelty","repair"],
    y:[Number(mixAdj.priority_adjust||0),Number(mixAdj.novelty_adjust||0),Number(mixAdj.repair_adjust||0)],
    type:"bar",
    name:"mix_adjust"
  }},
  {{
    x:["signal","constraint","delta"],
    y:[Number(stAdj.signal_adjust||0),Number(stAdj.constraint_adjust||0),Number(stAdj.delta_adjust||0)],
    type:"bar",
    name:"steering_adjust"
  }}
], {{ title:"Judge Feedback Vector", barmode:"group", yaxis:{{range:[-0.15,0.15]}} }}, {{ responsive: true }});

for (const r of (Array.isArray(S.risk_factors) ? S.risk_factors : [])) {{
  const li = document.createElement("li"); li.textContent = r;
  document.getElementById("risks").appendChild(li);
}}
for (const r of (Array.isArray(S.improvement_factors) ? S.improvement_factors : [])) {{
  const li = document.createElement("li"); li.textContent = r;
  document.getElementById("improvements").appendChild(li);
}}
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Judge dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_judge_output.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_judge_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_judge_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_judge_dashboard.json")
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

    print(f"civilization_judge_dashboard_html={p_html}")
    print(f"civilization_judge_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
