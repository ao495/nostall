"""Build dashboard for Civilization Navigation."""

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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def build_dashboard_payload(nav: Dict[str, Any], nodes: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    input_state = nav.get("input_state", {}) if isinstance(nav.get("input_state"), dict) else {}
    vec = summary.get("navigation_vector", {}) if isinstance(summary.get("navigation_vector"), dict) else {}
    mix = summary.get("insight_mix", {}) if isinstance(summary.get("insight_mix"), dict) else {}
    critical_list = nodes.get("critical_nodes", []) if isinstance(nodes.get("critical_nodes"), list) else []
    top_critical = critical_list[:5]
    return {
        "current_phase": str(input_state.get("current_phase", "")),
        "next_best_phase": str(nav.get("next_best_phase", "")),
        "navigation_vector": {
            "signal": round(_safe_float(vec.get("signal"), 0.0), 4),
            "constraint": round(_safe_float(vec.get("constraint"), 0.0), 4),
            "delta": round(_safe_float(vec.get("delta"), 0.0), 4),
        },
        "insight_mix": {
            "priority": round(_safe_float(mix.get("priority"), 0.0), 4),
            "novelty": round(_safe_float(mix.get("novelty"), 0.0), 4),
            "repair": round(_safe_float(mix.get("repair"), 0.0), 4),
        },
        "forecast_impact": summary.get("forecast_impact", {}) if isinstance(summary.get("forecast_impact"), dict) else {},
        "critical_nodes": top_critical,
        "recommended_actions": summary.get("recommended_actions", []) if isinstance(summary.get("recommended_actions"), list) else [],
        "generated_utc": str(nav.get("generated_utc", "")),
    }


def render_html(payload: Dict[str, Any], src_nav: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Navigation</title>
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
      <h2>Civilization Navigation</h2>
      <div>source: <code>{src_nav}</code> / <code>{src_summary}</code></div>
      <div>Current: <b id="phase_now"></b> → Next: <b id="phase_next"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="vector_plot"></div></div>
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="impact_plot"></div></div>
      <div class="card">
        <h3>Critical Nodes</h3>
        <ul id="critical_nodes"></ul>
      </div>
      <div class="card">
        <h3>Recommended Actions</h3>
        <ul id="actions"></ul>
      </div>
      <div class="card"><div id="phase_panel"></div></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase_now").textContent = S.current_phase || "";
document.getElementById("phase_next").textContent = S.next_best_phase || "";

const V = S.navigation_vector || {{}};
Plotly.newPlot("vector_plot", [{{
  x: ["signal", "constraint", "delta"],
  y: [Number(V.signal||0), Number(V.constraint||0), Number(V.delta||0)],
  type: "bar",
  marker: {{ color: ["#2563eb", "#16a34a", "#d97706"] }}
}}], {{
  title: "Navigation Vector",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});

const M = S.insight_mix || {{}};
Plotly.newPlot("mix_plot", [{{
  labels: ["priority", "novelty", "repair"],
  values: [Number(M.priority||0), Number(M.novelty||0), Number(M.repair||0)],
  type: "pie"
}}], {{
  title: "Recommended Insight Mix",
  margin: {{ l: 20, r: 20, t: 40, b: 20 }}
}}, {{ responsive: true }});

const I = S.forecast_impact || {{}};
const phaseLike = Number(((I.phase_likelihood||{{}}).Growth) || 0);
Plotly.newPlot("impact_plot", [{{
  x: ["ci_shift", "risk_reduction", "growth_likelihood"],
  y: [Number(I.ci_shift||0), Number(I.risk_reduction||0), phaseLike],
  type: "bar",
  marker: {{ color: ["#6366f1", "#ef4444", "#22c55e"] }}
}}], {{
  title: "Forecast Impact",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});

for (const n of (Array.isArray(S.critical_nodes) ? S.critical_nodes : [])) {{
  const li = document.createElement("li");
  li.textContent = `${{n.id || n}} (centrality=${{Number(n.centrality||0).toFixed(3)}})`;
  document.getElementById("critical_nodes").appendChild(li);
}}

for (const a of (Array.isArray(S.recommended_actions) ? S.recommended_actions : [])) {{
  const li = document.createElement("li");
  li.textContent = a;
  document.getElementById("actions").appendChild(li);
}}

Plotly.newPlot("phase_panel", [{{
  x: ["Current", "Next"],
  y: [1, 1],
  text: [S.current_phase || "", S.next_best_phase || ""],
  textposition: "inside",
  type: "bar",
  marker: {{ color: ["#f59e0b", "#22c55e"] }}
}}], {{
  title: "Phase Navigation",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ visible: false }}
}}, {{ responsive: true }});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Navigation dashboard.")
    parser.add_argument("--navigation-json", default="no_stall/research/civilization_navigation.json")
    parser.add_argument("--nodes-json", default="no_stall/research/civilization_navigation_nodes.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_navigation_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_navigation_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_navigation_dashboard.json")
    args = parser.parse_args()

    nav = _read_json(Path(args.navigation_json))
    nodes = _read_json(Path(args.nodes_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_dashboard_payload(nav, nodes, summary)

    out_html = Path(args.output_html)
    out_json = Path(args.output_dashboard_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload, args.navigation_json, args.summary_json), encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_navigation_dashboard_html={out_html}")
    print(f"civilization_navigation_dashboard_json={out_json}")


if __name__ == "__main__":
    main()
