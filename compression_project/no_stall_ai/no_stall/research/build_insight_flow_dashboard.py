"""Build dashboard for Insight Flow Feedback."""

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


def _diagnose(signal: Dict[str, Any]) -> str:
    decline = _safe_float(signal.get("decline_ratio"), 0.0)
    unlinked = _safe_float(signal.get("unlinked_ratio"), 0.0)
    growing = _safe_float(signal.get("growing_ratio"), 0.0)
    density_balance = _safe_float(signal.get("density_balance"), 0.0)
    if decline > 0.6:
        return "Recovery Mode"
    if unlinked > 0.3:
        return "Exploration Mode"
    if growing > 0.3:
        return "Growth Mode"
    if density_balance < 0.4:
        return "Convergence Mode"
    return "Balanced Mode"


def build_summary(profile: Dict[str, Any]) -> Dict[str, Any]:
    signal = profile.get("signal", {}) if isinstance(profile.get("signal"), dict) else {}
    ratio = profile.get("ratio", {}) if isinstance(profile.get("ratio"), dict) else {}
    return {
        "generated_utc": profile.get("generated_utc", ""),
        "flow_rate": round(_safe_float(profile.get("flow_rate"), 0.0), 6),
        "generated_count": int(_safe_float(profile.get("generated_count"), 0.0)),
        "ratio": {
            "priority": round(_safe_float(ratio.get("priority"), 0.0), 6),
            "novelty": round(_safe_float(ratio.get("novelty"), 0.0), 6),
            "repair": round(_safe_float(ratio.get("repair"), 0.0), 6),
        },
        "signal": {
            "decline_ratio": round(_safe_float(signal.get("decline_ratio"), 0.0), 6),
            "growing_ratio": round(_safe_float(signal.get("growing_ratio"), 0.0), 6),
            "unlinked_ratio": round(_safe_float(signal.get("unlinked_ratio"), 0.0), 6),
            "density_balance": round(_safe_float(signal.get("density_balance"), 0.0), 6),
        },
        "civilization_state": _diagnose(signal),
    }


def render_html(summary: Dict[str, Any], src_profile: str) -> str:
    data = json.dumps(summary, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Flow Feedback</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Insight Flow Feedback</h2>
      <div>profile source: <code>{src_profile}</code></div>
      <div>flow_rate: <span id="flow_rate"></span>, generated_count: <span id="generated_count"></span></div>
      <div>civilization_state: <span id="state"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="gauge_plot"></div></div>
      <div class="card"><div id="ratio_pie"></div></div>
      <div class="card"><div id="signal_bar"></div></div>
      <div class="card"><div id="meta_bar"></div></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("flow_rate").textContent = Number(S.flow_rate || 0).toFixed(3);
document.getElementById("generated_count").textContent = S.generated_count ?? 0;
document.getElementById("state").textContent = S.civilization_state || "";

Plotly.newPlot("gauge_plot", [{{
  type: "indicator",
  mode: "gauge+number",
  value: Number(S.flow_rate || 0),
  title: {{ text: "Flow Meter" }},
  gauge: {{
    axis: {{ range: [0, 1] }},
    bar: {{ color: "#1f5b8f" }},
    steps: [
      {{ range: [0, 0.35], color: "#e5e7eb" }},
      {{ range: [0.35, 0.7], color: "#c7d2fe" }},
      {{ range: [0.7, 1], color: "#93c5fd" }}
    ]
  }}
}}], {{ margin: {{ l: 24, r: 24, t: 44, b: 24 }} }}, {{ responsive: true }});

const ratio = S.ratio || {{}};
Plotly.newPlot("ratio_pie", [{{
  labels: ["priority", "novelty", "repair"],
  values: [Number(ratio.priority || 0), Number(ratio.novelty || 0), Number(ratio.repair || 0)],
  type: "pie"
}}], {{ title: "Injection Ratio", margin: {{ l: 8, r: 8, t: 44, b: 8 }} }}, {{ responsive: true }});

const sig = S.signal || {{}};
Plotly.newPlot("signal_bar", [{{
  x: ["decline", "growing", "unlinked", "density_balance"],
  y: [Number(sig.decline_ratio||0), Number(sig.growing_ratio||0), Number(sig.unlinked_ratio||0), Number(sig.density_balance||0)],
  type: "bar",
  marker: {{ color: ["#ef4444", "#22c55e", "#a855f7", "#0ea5e9"] }}
}}], {{ title: "Flow Signals", margin: {{ l: 50, r: 12, t: 44, b: 48 }}, yaxis: {{ range: [0,1] }} }}, {{ responsive: true }});

Plotly.newPlot("meta_bar", [{{
  x: ["generated_count"],
  y: [Number(S.generated_count || 0)],
  type: "bar",
  marker: {{ color: "#1f5b8f" }}
}}], {{ title: "Generation Count", margin: {{ l: 50, r: 12, t: 44, b: 48 }} }}, {{ responsive: true }});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight flow dashboard.")
    parser.add_argument("--profile-json", default="no_stall/research/insight_flow_profile.json")
    parser.add_argument("--output-html", default="no_stall/research/insight_flow_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/insight_flow_summary.json")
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
