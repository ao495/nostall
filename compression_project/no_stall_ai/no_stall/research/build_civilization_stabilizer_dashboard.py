"""Build dashboard for Civilization Auto-Stabilizer."""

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


def _mode_comment(mode: str) -> str:
    if mode == "RecoveryBoost":
        return "Recovery: DECLINE低減と構造修復のフェーズ"
    if mode == "Stabilize":
        return "Stabilize: 安定と成長準備のフェーズ"
    if mode == "GrowthPush":
        return "Growth: 探索強化とNovelty拡大のフェーズ"
    return "Peak: 精度向上と収束調整のフェーズ"


def build_dashboard_json(profile: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    mode = str(profile.get("stabilizer_mode", "Stabilize"))
    vector = profile.get("repair_vector", {}) if isinstance(profile.get("repair_vector"), dict) else {}
    state = profile.get("state", {}) if isinstance(profile.get("state"), dict) else {}
    return {
        "mode": mode,
        "comment": _mode_comment(mode),
        "repair_vector": {
            "repair_boost": round(_safe_float(vector.get("repair_boost"), 0.0), 4),
            "signal_boost": round(_safe_float(vector.get("signal_boost"), 0.0), 4),
            "constraint_boost": round(_safe_float(vector.get("constraint_boost"), 0.0), 4),
            "delta_adjust": round(_safe_float(vector.get("delta_adjust"), 0.0), 4),
        },
        "concept_targets": profile.get("concept_targets", []) if isinstance(profile.get("concept_targets"), list) else [],
        "law_targets": profile.get("law_targets", []) if isinstance(profile.get("law_targets"), list) else [],
        "ci_before": round(_safe_float(state.get("ci"), _safe_float(summary.get("ci_before"), 0.0)), 4),
        "expected_phase": "Growth" if mode in {"GrowthPush", "PeakTune"} else "Stabilize",
        "expectation": str(summary.get("expectation", "")),
        "timestamp": str(profile.get("timestamp", "")),
    }


def render_html(payload: Dict[str, Any], src_profile: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Auto-Stabilizer</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    .mode {{ font-size:28px; font-weight:700; }}
    ul {{ margin:8px 0 0 16px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Auto-Stabilizer</h2>
      <div>source: <code>{src_profile}</code> / <code>{src_summary}</code></div>
      <div class="mode" id="mode"></div>
      <div id="comment"></div>
      <div id="expectation"></div>
      <div>CI before: <span id="ci_before"></span> / Expected phase: <span id="expected_phase"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="vector_plot"></div></div>
      <div class="card">
        <h3>Concept Targets</h3>
        <ul id="concept_targets"></ul>
      </div>
      <div class="card">
        <h3>Law Targets</h3>
        <ul id="law_targets"></ul>
      </div>
      <div class="card"><div id="ci_plot"></div></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("mode").textContent = S.mode || "";
document.getElementById("comment").textContent = S.comment || "";
document.getElementById("expectation").textContent = S.expectation || "";
document.getElementById("ci_before").textContent = Number(S.ci_before || 0).toFixed(4);
document.getElementById("expected_phase").textContent = S.expected_phase || "";

const rv = S.repair_vector || {{}};
Plotly.newPlot("vector_plot", [{{
  x: ["repair_boost", "signal_boost", "constraint_boost", "delta_adjust"],
  y: [
    Number(rv.repair_boost || 0),
    Number(rv.signal_boost || 0),
    Number(rv.constraint_boost || 0),
    Number(rv.delta_adjust || 0)
  ],
  type: "bar",
  marker: {{
    color: ["#ef4444", "#3b82f6", "#22c55e", "#f59e0b"]
  }}
}}], {{
  title: "Repair Vector",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [-0.5, 0.5] }}
}}, {{ responsive: true }});

const conceptTargets = Array.isArray(S.concept_targets) ? S.concept_targets : [];
const lawTargets = Array.isArray(S.law_targets) ? S.law_targets : [];
for (const t of conceptTargets) {{
  const li = document.createElement("li");
  li.textContent = t;
  document.getElementById("concept_targets").appendChild(li);
}}
for (const t of lawTargets) {{
  const li = document.createElement("li");
  li.textContent = t;
  document.getElementById("law_targets").appendChild(li);
}}

Plotly.newPlot("ci_plot", [{{
  x: ["CI Before", "Expected (target)"],
  y: [Number(S.ci_before || 0), Number(S.expected_phase === "Growth" ? 0.5 : 0.35)],
  type: "bar",
  marker: {{ color: ["#6366f1", "#10b981"] }}
}}], {{
  title: "CI Comparison",
  margin: {{ l: 50, r: 20, t: 40, b: 40 }},
  yaxis: {{ range: [0, 1] }}
}}, {{ responsive: true }});
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Auto-Stabilizer dashboard.")
    parser.add_argument("--profile-json", default="no_stall/research/civilization_stabilizer_profile.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_stabilizer_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_stabilizer_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_stabilizer_dashboard.json")
    args = parser.parse_args()

    profile = _read_json(Path(args.profile_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_dashboard_json(profile, summary)

    out_html = Path(args.output_html)
    out_json = Path(args.output_dashboard_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload, args.profile_json, args.summary_json), encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_stabilizer_dashboard_html={out_html}")
    print(f"civilization_stabilizer_dashboard_json={out_json}")


if __name__ == "__main__":
    main()
