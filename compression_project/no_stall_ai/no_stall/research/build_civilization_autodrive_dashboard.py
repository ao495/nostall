"""Build dashboard for Civilization Auto-Drive."""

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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def build_payload(output: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "mode": str(summary.get("mode", output.get("mode", ""))),
        "phase": str(summary.get("phase", output.get("phase", ""))),
        "expected_phase_next": str(summary.get("expected_phase_next", output.get("expected_phase_next", ""))),
        "mix_before": output.get("mix_before", {}) if isinstance(output.get("mix_before"), dict) else {},
        "mix_after": summary.get("mix_after", {}) if isinstance(summary.get("mix_after"), dict) else {},
        "steering_before": output.get("steering_before", {}) if isinstance(output.get("steering_before"), dict) else {},
        "steering_after": summary.get("steering_after", {}) if isinstance(summary.get("steering_after"), dict) else {},
        "generation_before": int(_safe_float(output.get("generation_before"), 0.0)),
        "generation_after": int(_safe_float(summary.get("generation_after"), output.get("generation_after"),)),
        "stabilizer_adjustment": summary.get("stabilizer_adjustment", {}) if isinstance(summary.get("stabilizer_adjustment"), dict) else {},
        "expected_ci_gain": round(_safe_float(summary.get("expected_ci_gain"), 0.0), 4),
        "inputs": output.get("inputs", {}) if isinstance(output.get("inputs"), dict) else {},
        "safety_guard": summary.get("safety_guard", {}) if isinstance(summary.get("safety_guard"), dict) else {},
    }


def render_html(payload: Dict[str, Any], src_output: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Auto-Drive</title>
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
      <h2>Civilization Auto-Drive</h2>
      <div>source: <code>{src_output}</code> / <code>{src_summary}</code></div>
      <div>mode: <b id="mode"></b> | phase: <b id="phase"></b> → next: <b id="phase_next"></b></div>
      <div>expected CI gain: <b id="ci_gain"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="steering_plot"></div></div>
      <div class="card"><div id="generation_plot"></div></div>
      <div class="card"><div id="stabilizer_plot"></div></div>
      <div class="card"><div id="guard_plot"></div></div>
      <div class="card"><div id="flow_plot"></div></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("mode").textContent = S.mode || "";
document.getElementById("phase").textContent = S.phase || "";
document.getElementById("phase_next").textContent = S.expected_phase_next || "";
document.getElementById("ci_gain").textContent = Number(S.expected_ci_gain || 0).toFixed(4);

const MB = S.mix_before || {{}};
const MA = S.mix_after || {{}};
Plotly.newPlot("mix_plot", [
  {{ x:["priority","novelty","repair"], y:[Number(MB.priority||0),Number(MB.novelty||0),Number(MB.repair||0)], type:"bar", name:"before" }},
  {{ x:["priority","novelty","repair"], y:[Number(MA.priority||0),Number(MA.novelty||0),Number(MA.repair||0)], type:"bar", name:"after" }}
], {{ title:"Insight Mix Before/After", barmode:"group", yaxis:{{range:[0,1]}} }}, {{responsive:true}});

const SB = S.steering_before || {{}};
const SA = S.steering_after || {{}};
Plotly.newPlot("steering_plot", [
  {{ x:["signal","constraint","delta"], y:[Number(SB.signal||0),Number(SB.constraint||0),Number(SB.delta||0)], type:"bar", name:"before" }},
  {{ x:["signal","constraint","delta"], y:[Number(SA.signal_target||0),Number(SA.constraint_target||0),Number(SA.delta_target||0)], type:"bar", name:"after" }}
], {{ title:"Steering Before/After", barmode:"group", yaxis:{{range:[-1,1]}} }}, {{responsive:true}});

Plotly.newPlot("generation_plot", [{{
  x:["before","after"],
  y:[Number(S.generation_before||0), Number(S.generation_after||0)],
  type:"bar",
  marker:{{color:["#6b7280","#2563eb"]}}
}}], {{ title:"Generation Control" }}, {{responsive:true}});

const Z = S.stabilizer_adjustment || {{}};
Plotly.newPlot("stabilizer_plot", [{{
  x:["repair_boost","signal_boost","constraint_boost","delta_adjust"],
  y:[Number(Z.repair_boost||0),Number(Z.signal_boost||0),Number(Z.constraint_boost||0),Number(Z.delta_adjust||0)],
  type:"bar",
  marker:{{color:["#ef4444","#3b82f6","#16a34a","#d97706"]}}
}}], {{ title:"Stabilizer Adjustment", yaxis:{{range:[-0.25,0.25]}} }}, {{responsive:true}});

const G = S.safety_guard || {{}};
Plotly.newPlot("guard_plot", [{{
  x:["novelty_lock","steering_limit","mix_limit","gen_limit","spike_override"],
  y:[
    Number(G.novelty_locked ? 1 : 0),
    Number(G.steering_sum_limited ? 1 : 0),
    Number(G.mix_delta_limited ? 1 : 0),
    Number(G.generation_limited ? 1 : 0),
    Number(G.spike_override ? 1 : 0)
  ],
  type:"bar",
  marker:{{color:["#a855f7","#22c55e","#22c55e","#22c55e","#f59e0b"]}}
}}], {{ title:"Safety Guard Flags", yaxis:{{range:[0,1]}} }}, {{responsive:true}});

const I = S.inputs || {{}};
Plotly.newPlot("flow_plot", [{{
  x:["flow_rate","tension","cohesion","entropy","growth_prob","decline_risk"],
  y:[
    Number(I.flow_rate||0),
    Number(I.tension||0),
    Number(I.cohesion||0),
    Number(I.entropy||0),
    Number(I.growth_probability||0),
    Number(I.decline_risk||0)
  ],
  type:"bar",
  marker:{{color:"#1f5b8f"}}
}}], {{ title:"Inputs Snapshot", yaxis:{{range:[0,1]}} }}, {{responsive:true}});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Auto-Drive dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_autodrive_output.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_autodrive_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_autodrive_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_autodrive_dashboard.json")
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
    print(f"civilization_autodrive_dashboard_html={p_html}")
    print(f"civilization_autodrive_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
