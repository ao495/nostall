"""Build dashboard for Civilization Meta-Policy Engine."""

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


def build_payload(policy: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "policy_phase": str(policy.get("policy_phase", "")),
        "policy_window": int(_safe_float(policy.get("policy_window"), 0.0)),
        "policy_targets": policy.get("policy_targets", {}) if isinstance(policy.get("policy_targets"), dict) else {},
        "policy_constraints": policy.get("policy_constraints", {}) if isinstance(policy.get("policy_constraints"), dict) else {},
        "policy_directives": policy.get("policy_directives", []) if isinstance(policy.get("policy_directives"), list) else [],
        "meta_confidence_score": round(_safe_float(policy.get("meta_confidence_score"), 0.0), 4),
        "warnings": policy.get("warnings", []) if isinstance(policy.get("warnings"), list) else [],
        "timestamp": str(policy.get("timestamp", "")),
    }


def render_html(payload: Dict[str, Any], src_policy: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Meta-Policy</title>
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
      <h2>Civilization Meta-Policy Engine</h2>
      <div>source: <code>{src_policy}</code> / <code>{src_summary}</code></div>
      <div>policy phase: <b id="phase"></b> | window: <b id="window"></b> cycles | confidence: <b id="conf"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="targets_plot"></div></div>
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="constraints_plot"></div></div>
      <div class="card">
        <h3>Policy Directives</h3>
        <ul id="directives"></ul>
      </div>
      <div class="card">
        <h3>Warnings</h3>
        <ul id="warnings"></ul>
      </div>
      <div class="card">
        <h3>Policy Targets (Raw)</h3>
        <pre id="targets_json"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.policy_phase || "";
document.getElementById("window").textContent = String(S.policy_window || 0);
document.getElementById("conf").textContent = Number(S.meta_confidence_score || 0).toFixed(4);

const T = S.policy_targets || {{}};
const mix = T.insight_mix_target || {{}};
const steer = T.steering_target || {{}};
const gen = T.generation_plan || {{}};
document.getElementById("targets_json").textContent = JSON.stringify(T, null, 2);

Plotly.newPlot("targets_plot", [{{
  x:["ci_target","drift_target","generation_target"],
  y:[Number(T.ci_target||0), Number(T.drift_target||0), Number(gen.target_generation||0)],
  type:"bar",
  marker:{{color:["#2563eb","#ef4444","#22c55e"]}}
}}], {{
  title:"Policy Targets",
  yaxis:{{range:[0, Math.max(1, Number(gen.target_generation||0)+1)]}}
}}, {{responsive:true}});

Plotly.newPlot("mix_plot", [
  {{
    labels:["priority","novelty","repair"],
    values:[Number(mix.priority||0), Number(mix.novelty||0), Number(mix.repair||0)],
    type:"pie",
    name:"Insight Mix Target"
  }},
  {{
    x:["signal","constraint","delta"],
    y:[Number(steer.signal||0), Number(steer.constraint||0), Number(steer.delta||0)],
    type:"bar",
    name:"Steering Target"
  }}
], {{ title:"Mix / Steering Targets" }}, {{responsive:true}});

const C = S.policy_constraints || {{}};
const W = C.risk_weight || {{}};
Plotly.newPlot("constraints_plot", [{{
  x:["max_mix_shift","max_steering_shift","max_generation_shift","risk_drift","risk_entropy","risk_nonlinear"],
  y:[
    Number(C.max_mix_shift||0),
    Number(C.max_steering_shift||0),
    Number(C.max_generation_shift||0),
    Number(W.drift||0),
    Number(W.entropy||0),
    Number(W.nonlinear||0)
  ],
  type:"bar",
  marker:{{color:"#1f5b8f"}}
}}], {{ title:"Policy Constraints / Risk Weights" }}, {{responsive:true}});

for (const d of (Array.isArray(S.policy_directives) ? S.policy_directives : [])) {{
  const li = document.createElement("li"); li.textContent = d;
  document.getElementById("directives").appendChild(li);
}}
for (const w of (Array.isArray(S.warnings) ? S.warnings : [])) {{
  const li = document.createElement("li"); li.textContent = w;
  document.getElementById("warnings").appendChild(li);
}}
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Meta-Policy dashboard.")
    parser.add_argument("--policy-json", default="no_stall/research/civilization_metapolicy.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_metapolicy_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_metapolicy_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_metapolicy_dashboard.json")
    args = parser.parse_args()

    policy = _read_json(Path(args.policy_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_payload(policy, summary)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.policy_json, args.summary_json), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_metapolicy_dashboard_html={p_html}")
    print(f"civilization_metapolicy_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
