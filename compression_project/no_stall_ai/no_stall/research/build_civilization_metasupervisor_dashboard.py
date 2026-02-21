"""Build dashboard for Civilization Meta-Supervisor."""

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
        "meta_phase": str(output.get("meta_phase", "")),
        "meta_confidence_score": round(_safe_float(output.get("meta_confidence_score"), 0.0), 4),
        "meta_phase_scores": output.get("meta_phase_scores", {}) if isinstance(output.get("meta_phase_scores"), dict) else {},
        "evolution_plan": output.get("evolution_plan", {}) if isinstance(output.get("evolution_plan"), dict) else {},
        "long_term_bias": output.get("long_term_bias", {}) if isinstance(output.get("long_term_bias"), dict) else {},
        "consolidation_plan": output.get("consolidation_plan", {}) if isinstance(output.get("consolidation_plan"), dict) else {},
        "expansion_plan": output.get("expansion_plan", {}) if isinstance(output.get("expansion_plan"), dict) else {},
        "warnings": output.get("warnings", []) if isinstance(output.get("warnings"), list) else [],
        "trend_snapshot": output.get("trend_snapshot", {}) if isinstance(output.get("trend_snapshot"), dict) else {},
        "timestamp": str(output.get("timestamp", "")),
    }


def render_html(payload: Dict[str, Any], src_output: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Meta-Supervisor</title>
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
      <h2>Civilization Meta-Supervisor</h2>
      <div>source: <code>{src_output}</code> / <code>{src_summary}</code></div>
      <div>meta_phase: <b id="phase"></b> | confidence: <b id="confidence"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="phase_scores_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><div id="bias_plot"></div></div>
      <div class="card">
        <h3>Evolution Plan</h3>
        <pre id="plan_text"></pre>
      </div>
      <div class="card">
        <h3>Warnings</h3>
        <ul id="warnings"></ul>
      </div>
      <div class="card">
        <h3>Long-Term Bias (Raw)</h3>
        <pre id="bias_json"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.meta_phase || "";
document.getElementById("confidence").textContent = Number(S.meta_confidence_score || 0).toFixed(4);
document.getElementById("plan_text").textContent = JSON.stringify(S.evolution_plan || {{}}, null, 2);
document.getElementById("bias_json").textContent = JSON.stringify(S.long_term_bias || {{}}, null, 2);

const ps = S.meta_phase_scores || {{}};
const labels = Object.keys(ps);
const vals = labels.map(k => Number(ps[k] || 0));
Plotly.newPlot("phase_scores_plot", [{{
  x: labels, y: vals, type: "bar", marker: {{ color: "#1f5b8f" }}
}}], {{ title: "Meta-Phase Scores", yaxis: {{ range: [0,1] }} }}, {{ responsive: true }});

const T = S.trend_snapshot || {{}};
Plotly.newPlot("trend_plot", [{{
  x:["ci","tension","cohesion","entropy","drift_instability","growth_prob","decline_risk","flow_rate"],
  y:[
    Number(T.ci_current||0), Number(T.tension||0), Number(T.cohesion||0), Number(T.entropy||0),
    Number(T.drift_instability||0), Number(T.growth_probability||0), Number(T.decline_risk||0), Number(T.flow_rate||0)
  ],
  type:"bar",
  marker:{{color:"#2563eb"}}
}}], {{ title: "Long-Term Trend Snapshot", yaxis: {{ range: [0,1] }} }}, {{ responsive: true }});

const bias = S.long_term_bias || {{}};
const mix = bias.insight_mix || {{}};
const steer = bias.steering || {{}};
Plotly.newPlot("bias_plot", [
  {{
    x:["mix_priority","mix_novelty","mix_repair"],
    y:[Number(mix.priority||0), Number(mix.novelty||0), Number(mix.repair||0)],
    type:"bar",
    name:"insight_mix_bias"
  }},
  {{
    x:["steer_signal","steer_constraint","steer_delta"],
    y:[Number(steer.signal||0), Number(steer.constraint||0), Number(steer.delta||0)],
    type:"bar",
    name:"steering_bias"
  }}
], {{ title:"Long-Term Bias", barmode:"group", yaxis:{{range:[-0.3,0.3]}} }}, {{ responsive: true }});

for (const w of (Array.isArray(S.warnings) ? S.warnings : [])) {{
  const li = document.createElement("li");
  li.textContent = w;
  document.getElementById("warnings").appendChild(li);
}}
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Meta-Supervisor dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_metasupervisor_output.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_metasupervisor_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_metasupervisor_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_metasupervisor_dashboard.json")
    args = parser.parse_args()

    output = _read_json(Path(args.output_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_payload(output, summary)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.output_json, args.summary_json), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_metasupervisor_dashboard_html={p_html}")
    print(f"civilization_metasupervisor_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
