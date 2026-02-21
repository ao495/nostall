"""Build dashboard for Insight Steering."""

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
    except (json.JSONDecodeError, OSError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_summary(profile: Dict[str, Any]) -> Dict[str, Any]:
    direction = profile.get("direction", {}) if isinstance(profile.get("direction"), dict) else {}
    state = profile.get("state", {}) if isinstance(profile.get("state"), dict) else {}
    components = profile.get("components", {}) if isinstance(profile.get("components"), dict) else {}
    return {
        "generated_utc": profile.get("generated_utc", ""),
        "direction": {
            "signal": round(_safe_float(direction.get("signal"), 0.0), 6),
            "constraint": round(_safe_float(direction.get("constraint"), 0.0), 6),
            "delta": round(_safe_float(direction.get("delta"), 0.0), 6),
        },
        "state": {
            "mode": str(state.get("mode", "")),
            "notes": state.get("notes", []) if isinstance(state.get("notes"), list) else [],
        },
        "components": components,
    }


def render_html(summary: Dict[str, Any], src_profile: str) -> str:
    data = json.dumps(summary, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Steering</title>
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
      <h2>Insight Steering</h2>
      <div>profile source: <code>{src_profile}</code></div>
      <div>mode: <span id="mode"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="radar_plot"></div></div>
      <div class="card"><div id="component_plot"></div></div>
      <div class="card"><h3>Steering Notes</h3><ul id="notes"></ul></div>
      <div class="card"><div id="direction_bar"></div></div>
    </div>
  </div>
<script>
const S = {data};
const D = S.direction || {{}};
const C = S.components || {{}};
const ST = S.state || {{}};
document.getElementById("mode").textContent = ST.mode || "";

Plotly.newPlot("radar_plot", [{{
  type: "scatterpolar",
  r: [Number(D.signal||0), Number(D.constraint||0), Number(D.delta||0), Number(D.signal||0)],
  theta: ["signal", "constraint", "delta", "signal"],
  fill: "toself",
  name: "steering"
}}], {{
  title: "Steering 3-Axis Radar",
  polar: {{ radialaxis: {{ visible: true, range: [0, 1] }} }},
  margin: {{ l: 30, r: 30, t: 44, b: 30 }}
}}, {{ responsive: true }});

Plotly.newPlot("component_plot", [{{
  x: ["growing", "decline", "unlinked", "priority_signal", "law_strength"],
  y: [
    Number(C.vector_growing || 0),
    Number(C.vector_decline || 0),
    Number(C.vector_unlinked || 0),
    Number(C.priority_signal_vector || 0),
    Number(C.law_vector_strength || 0)
  ],
  type: "bar",
  marker: {{ color: "#1f5b8f" }}
}}], {{ title: "Steering Components", margin: {{ l: 50, r: 12, t: 44, b: 48 }}, yaxis: {{ range: [0,1] }} }}, {{ responsive: true }});

Plotly.newPlot("direction_bar", [{{
  x: ["signal", "constraint", "delta"],
  y: [Number(D.signal||0), Number(D.constraint||0), Number(D.delta||0)],
  type: "bar",
  marker: {{ color: ["#2563eb", "#16a34a", "#d97706"] }}
}}], {{ title: "Direction Vector", margin: {{ l: 50, r: 12, t: 44, b: 48 }}, yaxis: {{ range: [0,1] }} }}, {{ responsive: true }});

const notes = Array.isArray(ST.notes) ? ST.notes : [];
const ul = document.getElementById("notes");
for (const n of notes) {{
  const li = document.createElement("li");
  li.textContent = n;
  ul.appendChild(li);
}}
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight steering dashboard.")
    parser.add_argument("--profile-json", default="no_stall/research/insight_steering_profile.json")
    parser.add_argument("--output-html", default="no_stall/research/insight_steering_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/insight_steering_summary.json")
    args = parser.parse_args()

    profile = _read_json(Path(args.profile_json))
    summary = build_summary(profile)

    out_html = Path(args.output_html)
    out_summary = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(summary, args.profile_json), encoding="utf-8")
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"summary_json={out_summary}")


if __name__ == "__main__":
    main()
