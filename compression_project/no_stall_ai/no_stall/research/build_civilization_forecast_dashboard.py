"""Build dashboard for Civilization Forecast."""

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


def _risk_message(summary: Dict[str, Any]) -> str:
    decline_risk = _safe_float(summary.get("decline_risk"), 0.0)
    growth_prob = _safe_float(summary.get("growth_probability"), 0.0)
    if decline_risk > 0.30:
        return "文明は不安定化の兆候があります。"
    if growth_prob > 0.50:
        return "文明は成長局面に入る見込みです。"
    return "文明は安定推移を維持しています。"


def _phase_shift_message(forecast_rows: List[Dict[str, Any]]) -> str:
    for row in forecast_rows:
        ci = _safe_float(row.get("ci"), 0.0)
        if ci >= 0.40:
            step = int(_safe_float(row.get("step"), 0.0))
            phase = str(row.get("phase", "Growth"))
            return f"文明は約 {step} サイクル後に {phase} フェーズへ移行する可能性が高い"
    return "近未来7サイクルではフェーズ遷移は発生しにくい状態です"


def build_summary(payload: Dict[str, Any]) -> Dict[str, Any]:
    forecast = payload.get("forecast", []) if isinstance(payload.get("forecast"), list) else []
    summary = payload.get("summary", {}) if isinstance(payload.get("summary"), dict) else {}
    return {
        "horizon": int(_safe_float(payload.get("horizon"), 0.0)),
        "forecast": forecast,
        "summary": {
            "growth_probability": round(_safe_float(summary.get("growth_probability"), 0.0), 4),
            "peak_probability": round(_safe_float(summary.get("peak_probability"), 0.0), 4),
            "decline_risk": round(_safe_float(summary.get("decline_risk"), 0.0), 4),
            "expected_phase_shift": str(summary.get("expected_phase_shift", "none")),
        },
        "risk_message": _risk_message(summary),
        "phase_shift_message": _phase_shift_message(forecast),
    }


def render_html(summary_payload: Dict[str, Any], src_json: str) -> str:
    data = json.dumps(summary_payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Forecast</title>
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
      <h2>Civilization Forecast</h2>
      <div>source: <code>{src_json}</code></div>
      <div id="risk_msg"></div>
      <div id="shift_msg"></div>
    </div>
    <div class="grid">
      <div class="card"><div id="ci_plot"></div></div>
      <div class="card"><div id="phase_plot"></div></div>
      <div class="card"><div id="metrics_plot"></div></div>
      <div class="card"><div id="com_plot"></div></div>
    </div>
  </div>
<script>
const S = {data};
const F = Array.isArray(S.forecast) ? S.forecast : [];
document.getElementById("risk_msg").textContent = S.risk_message || "";
document.getElementById("shift_msg").textContent = S.phase_shift_message || "";

const steps = F.map(x => Number(x.step || 0));
const ci = F.map(x => Number(x.ci || 0));
const phase = F.map(x => String(x.phase || ""));
const tension = F.map(x => Number(x.tension || 0));
const cohesion = F.map(x => Number(x.cohesion || 0));
const entropy = F.map(x => Number(x.entropy || 0));
const comSignal = F.map(x => Number((x.center_of_mass||{{}}).signal || 0));
const comConstraint = F.map(x => Number((x.center_of_mass||{{}}).constraint || 0));
const comDelta = F.map(x => Number((x.center_of_mass||{{}}).delta || 0));

Plotly.newPlot("ci_plot", [{{
  x: steps, y: ci, type: "scatter", mode: "lines+markers", name: "CI",
  line: {{ color: "#2563eb", width: 3 }}
}}], {{
  title: "Future CI (7 cycles)",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});

const phaseColor = {{
  Recovery: "#ef4444",
  Stabilize: "#f59e0b",
  Growth: "#eab308",
  Peak: "#3b82f6",
  Convergence: "#22c55e"
}};
Plotly.newPlot("phase_plot", [{{
  x: steps,
  y: Array(steps.length).fill(1),
  type: "bar",
  marker: {{ color: phase.map(p => phaseColor[p] || "#6b7280") }},
  text: phase,
  textposition: "inside"
}}], {{
  title: "Phase Forecast",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ visible: false }}
}}, {{ responsive: true }});

Plotly.newPlot("metrics_plot", [
  {{ x: steps, y: tension, type: "scatter", mode: "lines+markers", name: "tension" }},
  {{ x: steps, y: cohesion, type: "scatter", mode: "lines+markers", name: "cohesion" }},
  {{ x: steps, y: entropy, type: "scatter", mode: "lines+markers", name: "entropy" }}
], {{
  title: "tension / cohesion / entropy",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});

Plotly.newPlot("com_plot", [
  {{ x: steps, y: comSignal, type: "scatter", mode: "lines+markers", name: "signal" }},
  {{ x: steps, y: comConstraint, type: "scatter", mode: "lines+markers", name: "constraint" }},
  {{ x: steps, y: comDelta, type: "scatter", mode: "lines+markers", name: "delta" }}
], {{
  title: "Center of Mass Forecast",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [-1, 1] }}
}}, {{ responsive: true }});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Forecast dashboard.")
    parser.add_argument("--forecast-json", default="no_stall/research/civilization_forecast.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_forecast_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_forecast_summary.json")
    args = parser.parse_args()

    payload = _read_json(Path(args.forecast_json))
    summary = build_summary(payload)
    out_html = Path(args.output_html)
    out_summary = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(summary, args.forecast_json), encoding="utf-8")
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"civilization_forecast_dashboard_html={out_html}")
    print(f"civilization_forecast_summary_json={out_summary}")


if __name__ == "__main__":
    main()
