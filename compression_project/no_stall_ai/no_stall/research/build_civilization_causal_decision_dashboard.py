"""Build dashboard for Civilization Causal-Decision (38th line)."""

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


def build_payload(decision: Dict[str, Any], action_plan: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    dv = decision.get("decision_vector", {}) if isinstance(decision.get("decision_vector"), dict) else {}
    return {
        "timestamp": str(decision.get("timestamp", "")),
        "target_factor": str(decision.get("target_factor", "")),
        "dominant_cause": str(decision.get("dominant_cause", "")),
        "decision_strength": round(_safe_float(decision.get("decision_strength"), 0.0), 4),
        "constraints_passed": bool(decision.get("constraints_passed", False)),
        "policy_adjustment_needed": bool(decision.get("policy_adjustment_needed", False)),
        "decision_vector": dv,
        "reasoning": decision.get("reasoning", []) if isinstance(decision.get("reasoning"), list) else [],
        "actions": action_plan.get("actions", []) if isinstance(action_plan.get("actions"), list) else [],
        "recommended_policy_adjustment": action_plan.get("recommended_policy_adjustment", {}),
        "history_tail": history[-20:],
    }


def render_html(payload: Dict[str, Any], src_decision: str, src_action: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Causal-Decision</title>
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
      <h2>Civilization Causal-Decision</h2>
      <div>source: <code>{src_decision}</code> / <code>{src_action}</code> / <code>{src_history}</code></div>
      <div>target: <b id="target"></b> | dominant: <b id="cause"></b> | strength: <b id="strength"></b></div>
      <div>constraints_passed: <b id="constraints"></b> | policy_adjustment_needed: <b id="policy"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="steer_plot"></div></div>
      <div class="card"><div id="gen_plot"></div></div>
      <div class="card"><div id="history_plot"></div></div>
      <div class="card">
        <h3>Action Plan</h3>
        <ul id="actions"></ul>
      </div>
      <div class="card">
        <h3>Reasoning / Policy Adjustment</h3>
        <pre id="reasoning"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const D = S.decision_vector || {{}};
const mixBefore = D.mix_before || {{}};
const mixAfter = D.mix_after || {{}};
const stBefore = D.steering_before || {{}};
const stAfter = D.steering_after || {{}};
document.getElementById("target").textContent = S.target_factor || "";
document.getElementById("cause").textContent = S.dominant_cause || "";
document.getElementById("strength").textContent = Number(S.decision_strength || 0).toFixed(4);
document.getElementById("constraints").textContent = String(Boolean(S.constraints_passed));
document.getElementById("policy").textContent = String(Boolean(S.policy_adjustment_needed));

Plotly.newPlot("mix_plot", [
  {{x:["priority","novelty","repair"], y:[Number(mixBefore.priority||0),Number(mixBefore.novelty||0),Number(mixBefore.repair||0)], type:"bar", name:"before"}},
  {{x:["priority","novelty","repair"], y:[Number(mixAfter.priority||0),Number(mixAfter.novelty||0),Number(mixAfter.repair||0)], type:"bar", name:"after"}}
], {{title:"Insight Mix Before/After", barmode:"group", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

Plotly.newPlot("steer_plot", [
  {{x:["signal","constraint","delta"], y:[Number(stBefore.signal||0),Number(stBefore.constraint||0),Number(stBefore.delta||0)], type:"bar", name:"before"}},
  {{x:["signal","constraint","delta"], y:[Number(stAfter.signal||0),Number(stAfter.constraint||0),Number(stAfter.delta||0)], type:"bar", name:"after"}}
], {{title:"Steering Before/After", barmode:"group", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

Plotly.newPlot("gen_plot", [{{
  x:["generation_before","generation_step","generation_after","risk_adjustment"],
  y:[Number(D.generation_before||0), Number(D.generation_step||0), Number(D.generation_after||0), Number(D.risk_adjustment||0)],
  type:"bar",
  marker:{{color:["#2563eb","#7c3aed","#16a34a","#ef4444"]}}
}}], {{title:"Generation / Risk Decision"}}, {{responsive:true}});

const H = Array.isArray(S.history_tail) ? S.history_tail : [];
Plotly.newPlot("history_plot", [{{
  x: H.map((_,i)=>i+1),
  y: H.map(h=>Number(h.decision_strength||0)),
  type:"scatter",
  mode:"lines+markers"
}}], {{title:"Decision Strength Trend (history)", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

for (const a of (Array.isArray(S.actions) ? S.actions : [])) {{
  const li = document.createElement("li");
  li.textContent = a;
  document.getElementById("actions").appendChild(li);
}}
const reasons = Array.isArray(S.reasoning) ? S.reasoning : [];
document.getElementById("reasoning").textContent =
  JSON.stringify({{reasoning: reasons, recommended_policy_adjustment: S.recommended_policy_adjustment || {{}}}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Causal-Decision dashboard.")
    parser.add_argument("--decision-json", default="no_stall/research/civilization_causal_decision.json")
    parser.add_argument("--action-plan-json", default="no_stall/research/civilization_causal_action_plan.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_causal_decision_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_causal_decision_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_causal_decision_dashboard.json")
    args = parser.parse_args()

    decision = _read_json(Path(args.decision_json))
    action_plan = _read_json(Path(args.action_plan_json))
    history = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(decision, action_plan, history)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(
        render_html(payload, args.decision_json, args.action_plan_json, args.history_jsonl),
        encoding="utf-8",
    )
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_causal_decision_dashboard_html={p_html}")
    print(f"civilization_causal_decision_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
