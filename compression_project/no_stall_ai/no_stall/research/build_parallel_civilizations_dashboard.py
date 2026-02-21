"""Build dashboard for Parallel Civilizations (51st line)."""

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
        "parallel_phase": str(core.get("parallel_phase", "")),
        "num_civilizations": int(_safe_float(core.get("num_civilizations"), 0)),
        "parallel_civilization_tensor": core.get("parallel_civilization_tensor", {}) if isinstance(core.get("parallel_civilization_tensor"), dict) else {},
        "civilization_stability": core.get("civilization_stability", {}) if isinstance(core.get("civilization_stability"), dict) else {},
        "local_divergence": core.get("local_divergence", {}) if isinstance(core.get("local_divergence"), dict) else {},
        "interaction_strength": _safe_float(core.get("interaction_strength"), 0.0),
        "civilization_divergence_score": _safe_float(core.get("civilization_divergence_score"), 0.0),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "eliminated_civilizations": core.get("eliminated_civilizations", []) if isinstance(core.get("eliminated_civilizations"), list) else [],
        "forked_civilizations": core.get("forked_civilizations", []) if isinstance(core.get("forked_civilizations"), list) else [],
        "merged_pairs": core.get("merged_pairs", []) if isinstance(core.get("merged_pairs"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-30:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Parallel Civilizations</title>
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
      <h2>Parallel Civilizations Processor</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | divergence: <b id="cds"></b> | interaction: <b id="is"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="overview_plot"></div></div>
      <div class="card"><div id="distance_plot"></div></div>
      <div class="card"><div id="stability_plot"></div></div>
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
document.getElementById("phase").textContent = S.parallel_phase || "";
document.getElementById("cds").textContent = Number(S.civilization_divergence_score||0).toFixed(4);
document.getElementById("is").textContent = Number(S.interaction_strength||0).toFixed(4);

Plotly.newPlot("overview_plot", [
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.civilization_divergence_score||0),
    domain:{{x:[0,0.48], y:[0,1]}},
    title:{{text:"Divergence Score"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:"indicator",
    mode:"gauge+number",
    value:Number(S.interaction_strength||0),
    domain:{{x:[0.52,1], y:[0,1]}},
    title:{{text:"Interaction Strength"}},
    gauge:{{axis:{{range:[0,1]}}}}
  }}
], {{title:"Parallel Civilization Overview"}}, {{responsive:true}});

const T = S.parallel_civilization_tensor || {{}};
const labels = Array.isArray(T.labels) ? T.labels : [];
const dist = Array.isArray(T.distance_matrix) ? T.distance_matrix : [];
Plotly.newPlot("distance_plot", [{{
  z: dist, x: labels, y: labels, type:"heatmap", colorscale:"Plasma", zmin:0, zmax:1
}}], {{title:"Parallel Civilization Tensor (Distance)"}}, {{responsive:true}});

const st = S.civilization_stability || {{}};
const ld = S.local_divergence || {{}};
const civIds = Object.keys(st);
Plotly.newPlot("stability_plot", [
  {{x:civIds, y:civIds.map(k=>Number(st[k]||0)), type:"bar", name:"stability"}},
  {{x:civIds, y:civIds.map(k=>Number(ld[k]||0)), type:"bar", name:"local_divergence"}}
], {{title:"Civilization Stability / Local Divergence", barmode:"group", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot("trend_plot", [
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.civilization_divergence_score||0)), type:"scatter", mode:"lines+markers", name:"divergence"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.interaction_strength||0)), type:"scatter", mode:"lines+markers", name:"interaction"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.eliminated_count||0)), type:"scatter", mode:"lines+markers", name:"eliminated"}},
  {{x:H.map(r=>String(r.timestamp||"")), y:H.map(r=>Number(r.forked_count||0)), type:"scatter", mode:"lines+markers", name:"forked"}}
], {{title:"Parallel Civilization Trend"}}, {{responsive:true}});

document.getElementById("actions").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById("summary").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Parallel Civilizations dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/parallel_civilizations.json")
    parser.add_argument("--summary-json", default="no_stall/research/parallel_civilizations_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/parallel_civilizations_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/parallel_civilizations_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/parallel_civilizations_dashboard.json")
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

    print(f"parallel_civilizations_dashboard_html={p_html}")
    print(f"parallel_civilizations_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
