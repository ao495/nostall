"""Build dashboard for Civilization Index."""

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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _phase_message(phase: str) -> str:
    if phase == "Recovery":
        return "文明は再建中。Repair 投入を継続する最適フェーズです。"
    if phase == "Stabilize":
        return "文明は安定化段階。探索を徐々に増やすのが有効です。"
    if phase == "Growth":
        return "文明は成長フェーズ。Novelty と Signal を強める時期です。"
    if phase == "Peak":
        return "文明は創造ピーク。Constraint を加えて精度を高めましょう。"
    return "文明は収束段階。総合理解と定着へ向かう最良の状態です。"


def _phase_color(phase: str) -> str:
    mapping = {
        "Recovery": "#ef4444",
        "Stabilize": "#f59e0b",
        "Growth": "#eab308",
        "Peak": "#3b82f6",
        "Convergence": "#22c55e",
    }
    return mapping.get(phase, "#6b7280")


def build_summary(ci_data: Dict[str, Any], history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ci = _safe_float(ci_data.get("ci"), 0.0)
    phase = str(ci_data.get("phase", "Recovery"))
    metrics = ci_data.get("metrics", {}) if isinstance(ci_data.get("metrics"), dict) else {}
    recent = history_rows[-30:]
    trend_values = [_safe_float(x.get("ci"), 0.0) for x in recent]
    trend_labels = [str(x.get("timestamp", "")) for x in recent]
    delta = 0.0
    if len(trend_values) >= 2:
        delta = trend_values[-1] - trend_values[0]
    return {
        "ci": round(ci, 4),
        "phase": phase,
        "phase_color": _phase_color(phase),
        "phase_message": _phase_message(phase),
        "metrics": {
            "growth_rate": round(_safe_float(metrics.get("growth_rate"), 0.0), 4),
            "stability": round(_safe_float(metrics.get("stability"), 0.0), 4),
            "diversity": round(_safe_float(metrics.get("diversity"), 0.0), 4),
            "priority_strength": round(_safe_float(metrics.get("priority_strength"), 0.0), 4),
            "flow_efficiency": round(_safe_float(metrics.get("flow_efficiency"), 0.0), 4),
            "novelty_rate": round(_safe_float(metrics.get("novelty_rate"), 0.0), 4),
            "decline_pressure": round(_safe_float(metrics.get("decline_pressure"), 0.0), 4),
        },
        "trend": {
            "labels": trend_labels,
            "values": trend_values,
            "delta": round(delta, 4),
            "count": len(trend_values),
        },
        "timestamp": str(ci_data.get("timestamp", "")),
    }


def render_html(summary: Dict[str, Any], src_ci: str, src_history: str) -> str:
    data = json.dumps(summary, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Index</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    .phase {{ font-weight:700; padding:4px 10px; border-radius:999px; color:#fff; display:inline-block; }}
    .msg {{ font-size:14px; margin-top:8px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Index</h2>
      <div>source: <code>{src_ci}</code> / history: <code>{src_history}</code></div>
      <div style="margin-top:8px;">phase: <span id="phase_badge" class="phase"></span></div>
      <div id="phase_msg" class="msg"></div>
    </div>
    <div class="grid">
      <div class="card"><div id="gauge_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><div id="radar_plot"></div></div>
      <div class="card"><div id="bar_plot"></div></div>
    </div>
  </div>
<script>
const S = {data};
const M = S.metrics || {{}};
const T = S.trend || {{}};
const ci = Number(S.ci || 0);
const phase = String(S.phase || "Recovery");
const phaseColor = String(S.phase_color || "#6b7280");

const badge = document.getElementById("phase_badge");
badge.textContent = phase;
badge.style.background = phaseColor;
document.getElementById("phase_msg").textContent = String(S.phase_message || "");

Plotly.newPlot("gauge_plot", [{{
  type: "indicator",
  mode: "gauge+number",
  value: ci,
  number: {{ valueformat: ".4f" }},
  gauge: {{
    axis: {{ range: [0, 1] }},
    bar: {{ color: phaseColor }},
    steps: [
      {{ range:[0.0,0.2], color:"#fee2e2" }},
      {{ range:[0.2,0.4], color:"#ffedd5" }},
      {{ range:[0.4,0.6], color:"#fef9c3" }},
      {{ range:[0.6,0.8], color:"#dbeafe" }},
      {{ range:[0.8,1.0], color:"#dcfce7" }}
    ]
  }},
  title: {{ text: "CI Gauge" }}
}}], {{ margin: {{ l: 20, r: 20, t: 40, b: 20 }} }}, {{ responsive: true }});

Plotly.newPlot("trend_plot", [{{
  x: Array.isArray(T.labels) ? T.labels : [],
  y: Array.isArray(T.values) ? T.values : [],
  mode: "lines+markers",
  line: {{ color: "#1f5b8f", width: 2 }},
  marker: {{ size: 6 }}
}}], {{
  title: "CI Trend (latest 30)",
  margin: {{ l: 50, r: 20, t: 40, b: 80 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});

Plotly.newPlot("radar_plot", [{{
  type: "scatterpolar",
  r: [
    Number(M.growth_rate || 0),
    Number(M.stability || 0),
    Number(M.diversity || 0),
    Number(M.priority_strength || 0),
    Number(M.flow_efficiency || 0),
    Number(M.novelty_rate || 0),
    Number(1 - Number(M.decline_pressure || 0)),
    Number(M.growth_rate || 0)
  ],
  theta: [
    "growth_rate",
    "stability",
    "diversity",
    "priority_strength",
    "flow_efficiency",
    "novelty_rate",
    "anti_decline",
    "growth_rate"
  ],
  fill: "toself",
  name: "metrics"
}}], {{
  title: "Metric Balance",
  polar: {{ radialaxis: {{ visible: true, range: [0,1] }} }},
  margin: {{ l: 30, r: 30, t: 40, b: 20 }}
}}, {{ responsive: true }});

Plotly.newPlot("bar_plot", [{{
  x: ["growth","stability","diversity","priority","flow","novelty","decline"],
  y: [
    Number(M.growth_rate || 0),
    Number(M.stability || 0),
    Number(M.diversity || 0),
    Number(M.priority_strength || 0),
    Number(M.flow_efficiency || 0),
    Number(M.novelty_rate || 0),
    Number(M.decline_pressure || 0)
  ],
  type: "bar",
  marker: {{
    color: ["#22c55e","#3b82f6","#06b6d4","#6366f1","#f59e0b","#a855f7","#ef4444"]
  }}
}}], {{
  title: "Raw Metrics",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0,1] }}
}}, {{ responsive: true }});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build civilization index dashboard.")
    parser.add_argument("--index-json", default="no_stall/research/civilization_index.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_index_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_index_dashboard.html")
    parser.add_argument("--output-summary-json", default="no_stall/research/civilization_index_summary.json")
    args = parser.parse_args()

    ci_data = _read_json(Path(args.index_json))
    history = _read_jsonl(Path(args.history_jsonl))
    summary = build_summary(ci_data, history)

    out_html = Path(args.output_html)
    out_summary = Path(args.output_summary_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_summary.parent.mkdir(parents=True, exist_ok=True)

    out_html.write_text(render_html(summary, args.index_json, args.history_jsonl), encoding="utf-8")
    out_summary.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_index_dashboard_html={out_html}")
    print(f"civilization_index_summary_json={out_summary}")


if __name__ == "__main__":
    main()
