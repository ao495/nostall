"""Build dashboard for Civilization Diversity & Coherence Regulator (52nd line)."""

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


def build_payload(core: Dict[str, Any], summary: Dict[str, Any], history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "timestamp": str(core.get("timestamp", "")),
        "regulator_phase": str(core.get("regulator_phase", "")),
        "diversity_index": _safe_float(core.get("diversity_index"), 0.0),
        "coherence_index": _safe_float(core.get("coherence_index"), 0.0),
        "divergence_score": _safe_float(core.get("divergence_score"), 0.0),
        "interaction_strength": _safe_float(core.get("interaction_strength"), 0.0),
        "global_adjustments": core.get("global_adjustments", {}) if isinstance(core.get("global_adjustments"), dict) else {},
        "expected_effect": core.get("expected_effect", {}) if isinstance(core.get("expected_effect"), dict) else {},
        "risk_level": str(core.get("risk_level", "")),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-40:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Diversity & Coherence Regulator</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1320px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Diversity & Coherence Regulator</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | divergence: <b id="div"></b> | coherence: <b id="coh"></b> | risk: <b id="risk"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="main_plot"></div></div>
      <div class="card"><div id="adjust_plot"></div></div>
      <div class="card"><div id="effect_plot"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card">
        <h3>Actions</h3>
        <pre id="actions"></pre>
      </div>
      <div class="card">
        <h3>Summary</h3>
        <pre id="summary"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.regulator_phase || "";
document.getElementById("div").textContent = Number(S.divergence_score||0).toFixed(4);
document.getElementById("coh").textContent = Number(S.coherence_index||0).toFixed(4);
document.getElementById("risk").textContent = S.risk_level || "";

Plotly.newPlot("main_plot", [
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.diversity_index||0),
    domain:{{x:[0,0.48], y:[0,1]}},
    title:{{text:"Diversity Index"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.coherence_index||0),
    domain:{{x:[0.52,1], y:[0,1]}},
    title:{{text:"Coherence Index"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }}
], {{title:"Diversity / Coherence"}}, {{responsive:true}});

const G = S.global_adjustments || {{}};
Plotly.newPlot("adjust_plot", [{{
  x:["interaction_decay_k","behavior_shift_pct","tensor_noise_pct","merge_threshold_scale","coherence_decay","coherence_boost"],
  y:[
    Number(G.interaction_decay_k||0),
    Number(G.behavior_shift_pct||0),
    Number(G.tensor_noise_pct||0),
    Number(G.merge_threshold_scale||0),
    Number(G.coherence_decay||0),
    Number(G.coherence_boost||0)
  ],
  type:"bar",
  marker:{{color:["#2563eb","#0ea5e9","#6366f1","#f59e0b","#ef4444","#16a34a"]}}
}}], {{title:"Global Adjustments"}}, {{responsive:true}});

const E = S.expected_effect || {{}};
Plotly.newPlot("effect_plot", [{{
  x:["expected_divergence_shift","expected_coherence_shift"],
  y:[Number(E.expected_divergence_shift||0), Number(E.expected_coherence_shift||0)],
  type:"bar",
  marker:{{color:["#9333ea","#16a34a"]}}
}}], {{title:"Expected Effect", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.divergence_score||0)), type:"scatter", mode:"lines+markers", name:"divergence"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.coherence_index||0)), type:"scatter", mode:"lines+markers", name:"coherence"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.diversity_index||0)), type:"scatter", mode:"lines+markers", name:"diversity"}}
], {{title:"Regulator Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Diversity & Coherence dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_diversity_coherence.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_diversity_coherence_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_diversity_coherence_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_diversity_coherence_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_diversity_coherence_dashboard.json")
    args = parser.parse_args()

    core = _read_json(Path(args.core_json))
    summary = _read_json(Path(args.summary_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(core, summary, history_rows)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.core_json, args.summary_json, args.history_jsonl), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_diversity_coherence_dashboard_html={p_html}")
    print(f"civilization_diversity_coherence_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
