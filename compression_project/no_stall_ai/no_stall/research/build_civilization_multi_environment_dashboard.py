"""Build dashboard for Civilization Multi-Environment Simulation (56th line)."""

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
        "multi_environment_phase": str(core.get("multi_environment_phase", "")),
        "environment_count": int(_safe_float(core.get("environment_count"), 0)),
        "environment_rows": core.get("environment_rows", []) if isinstance(core.get("environment_rows"), list) else [],
        "civilization_scores_by_environment": core.get("civilization_scores_by_environment", {}) if isinstance(core.get("civilization_scores_by_environment"), dict) else {},
        "environment_differentiation_index": _safe_float(core.get("environment_differentiation_index"), 0.0),
        "multi_environment_stability": _safe_float(core.get("multi_environment_stability"), 0.0),
        "average_environment_pressure": _safe_float(core.get("average_environment_pressure"), 0.0),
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
  <title>NoStall Multi-Environment Simulation</title>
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
      <h2>Civilization Multi-Environment Simulation</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | EDI: <b id="edi"></b> | stability: <b id="stb"></b> | avg_pressure: <b id="ap"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="main_plot"></div></div>
      <div class="card"><div id="env_plot"></div></div>
      <div class="card"><div id="score_heat"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><h3>Actions</h3><pre id="actions"></pre></div>
      <div class="card"><h3>Summary</h3><pre id="summary"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("phase").textContent = S.multi_environment_phase || "";
document.getElementById("edi").textContent = Number(S.environment_differentiation_index||0).toFixed(4);
document.getElementById("stb").textContent = Number(S.multi_environment_stability||0).toFixed(4);
document.getElementById("ap").textContent = Number(S.average_environment_pressure||0).toFixed(4);

Plotly.newPlot("main_plot", [
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.environment_differentiation_index||0),
    domain:{{x:[0,0.48], y:[0,1]}},
    title:{{text:"Env Differentiation"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.multi_environment_stability||0),
    domain:{{x:[0.52,1], y:[0,1]}},
    title:{{text:"Multi-Env Stability"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }}
], {{title:"Multi-Environment Overview"}}, {{responsive:true}});

const rows = Array.isArray(S.environment_rows) ? S.environment_rows : [];
Plotly.newPlot("env_plot", [
  {{x:rows.map(r=>String(r.environment||"")), y:rows.map(r=>Number(r.constraint_pressure||0)), type:"bar", name:"constraint_pressure"}},
  {{x:rows.map(r=>String(r.environment||"")), y:rows.map(r=>Number(r.avg_civilization_fitness||0)), type:"bar", name:"avg_fitness"}}
], {{title:"Environment Pressure vs Fitness", barmode:"group", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const scoreMap = S.civilization_scores_by_environment || {{}};
const envs = Object.keys(scoreMap);
const civSet = new Set();
envs.forEach(e => Object.keys(scoreMap[e]||{{}}).forEach(c => civSet.add(c)));
const civs = Array.from(civSet);
const z = envs.map(e => civs.map(c => Number((scoreMap[e]||{{}})[c]||0)));
Plotly.newPlot("score_heat", [{{z:z, x:civs, y:envs, type:"heatmap", colorscale:"Viridis", zmin:0, zmax:1}}], {{title:"Civilization Fitness by Environment"}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.environment_differentiation_index||0)), type:"scatter", mode:"lines+markers", name:"EDI"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.multi_environment_stability||0)), type:"scatter", mode:"lines+markers", name:"stability"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.average_environment_pressure||0)), type:"scatter", mode:"lines+markers", name:"avg_pressure"}}
], {{title:"Multi-Environment Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Multi-Environment dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_multi_environment.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_multi_environment_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_multi_environment_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_multi_environment_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_multi_environment_dashboard.json")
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

    print(f"civilization_multi_environment_dashboard_html={p_html}")
    print(f"civilization_multi_environment_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
