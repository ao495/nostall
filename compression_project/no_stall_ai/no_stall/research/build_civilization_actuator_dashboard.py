"""Build dashboard for Civilization Actuator Layer."""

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


def build_dashboard_payload(output: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    phase = str(summary.get("phase", output.get("phase", "")))
    return {
        "phase": phase,
        "actuator_mode": str(summary.get("actuator_mode", "normal")),
        "target_generation": int(_safe_float(summary.get("target_generation"), 0.0)),
        "insight_mix": summary.get("applied_insight_mix", {}) if isinstance(summary.get("applied_insight_mix"), dict) else {},
        "steering_before": (
            output.get("steering_adjustment", {}).get("before", {})
            if isinstance(output.get("steering_adjustment"), dict)
            else {}
        ),
        "steering_after": summary.get("steering_after", {}) if isinstance(summary.get("steering_after"), dict) else {},
        "stabilizer_adjustment": summary.get("stabilizer_adjustment", {}) if isinstance(summary.get("stabilizer_adjustment"), dict) else {},
        "expected_ci_gain": round(_safe_float(summary.get("expected_ci_gain"), 0.0), 4),
        "phase_next": str(summary.get("phase_next", "")),
        "safety_guard": summary.get("safety_guard", {}) if isinstance(summary.get("safety_guard"), dict) else {},
        "recommended_actions": summary.get("recommended_actions", []) if isinstance(summary.get("recommended_actions"), list) else [],
    }


def render_html(payload: Dict[str, Any], src_output: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Actuator</title>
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
      <h2>Civilization Actuator Layer</h2>
      <div>source: <code>{src_output}</code> / <code>{src_summary}</code></div>
      <div>mode: <b id="mode"></b> | phase: <b id="phase"></b> → next: <b id="phase_next"></b></div>
      <div>target generation: <b id="target_generation"></b> | expected CI gain: <b id="ci_gain"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="steering_plot"></div></div>
      <div class="card"><div id="stabilizer_plot"></div></div>
      <div class="card"><div id="guard_plot"></div></div>
      <div class="card">
        <h3>Recommended Actions</h3>
        <ul id="actions"></ul>
      </div>
      <div class="card"><div id="phase_panel"></div></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("mode").textContent = S.actuator_mode || "";
document.getElementById("phase").textContent = S.phase || "";
document.getElementById("phase_next").textContent = S.phase_next || "";
document.getElementById("target_generation").textContent = String(S.target_generation || 0);
document.getElementById("ci_gain").textContent = Number(S.expected_ci_gain || 0).toFixed(4);

const M = S.insight_mix || {{}};
Plotly.newPlot("mix_plot", [{{
  labels: ["priority", "novelty", "repair"],
  values: [Number(M.priority||0), Number(M.novelty||0), Number(M.repair||0)],
  type: "pie"
}}], {{
  title: "Insight Mix",
  margin: {{ l: 20, r: 20, t: 40, b: 20 }}
}}, {{ responsive: true }});

const B = S.steering_before || {{}};
const A = S.steering_after || {{}};
Plotly.newPlot("steering_plot", [
  {{ x: ["signal","constraint","delta"], y: [Number(B.signal||0), Number(B.constraint||0), Number(B.delta||0)], type:"bar", name:"before" }},
  {{ x: ["signal","constraint","delta"], y: [Number(A.signal_target||0), Number(A.constraint_target||0), Number(A.delta_target||0)], type:"bar", name:"after" }}
], {{
  title: "Steering Before/After",
  barmode: "group",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [-1, 1] }}
}}, {{ responsive: true }});

const Z = S.stabilizer_adjustment || {{}};
Plotly.newPlot("stabilizer_plot", [{{
  x: ["repair_boost","signal_boost","constraint_boost","delta_adjust","novelty_boost"],
  y: [Number(Z.repair_boost||0), Number(Z.signal_boost||0), Number(Z.constraint_boost||0), Number(Z.delta_adjust||0), Number(Z.novelty_boost||0)],
  type: "bar",
  marker: {{ color: ["#ef4444","#3b82f6","#16a34a","#d97706","#a855f7"] }}
}}], {{
  title: "Stabilizer Adjustment",
  margin: {{ l: 50, r: 20, t: 40, b: 50 }},
  yaxis: {{ range: [-0.25, 0.25] }}
}}, {{ responsive: true }});

const G = S.safety_guard || {{}};
Plotly.newPlot("guard_plot", [{{
  x: ["steering", "generation", "stabilizer"],
  y: [
    Number(G.steering_delta_limit_ok ? 1 : 0),
    Number(G.generation_limit_ok ? 1 : 0),
    Number(G.stabilizer_limit_ok ? 1 : 0)
  ],
  type: "bar",
  marker: {{ color: ["#22c55e","#22c55e","#22c55e"] }}
}}], {{
  title: "Safety Guard",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});

for (const a of (Array.isArray(S.recommended_actions) ? S.recommended_actions : [])) {{
  const li = document.createElement("li");
  li.textContent = a;
  document.getElementById("actions").appendChild(li);
}}

Plotly.newPlot("phase_panel", [{{
  x: ["Current", "Next"],
  y: [1, 1],
  text: [S.phase || "", S.phase_next || ""],
  textposition: "inside",
  type: "bar",
  marker: {{ color: ["#f59e0b", "#22c55e"] }}
}}], {{
  title: "Phase Projection",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ visible: false }}
}}, {{ responsive: true }});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Actuator dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_actuator_output.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_actuator_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_actuator_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_actuator_dashboard.json")
    args = parser.parse_args()

    output = _read_json(Path(args.output_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_dashboard_payload(output, summary)

    out_html = Path(args.output_html)
    out_json = Path(args.output_dashboard_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload, args.output_json, args.summary_json), encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_actuator_dashboard_html={out_html}")
    print(f"civilization_actuator_dashboard_json={out_json}")


if __name__ == "__main__":
    main()
