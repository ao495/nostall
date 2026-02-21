"""Build dashboard for Civilization Clade Interaction (62nd line)."""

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
        "interaction_phase": str(core.get("interaction_phase", "")),
        "competition_pressure": _safe_float(core.get("competition_pressure"), 0.0),
        "cooperation_gain": _safe_float(core.get("cooperation_gain"), 0.0),
        "interference_index": _safe_float(core.get("interference_index"), 0.0),
        "hybridization_potential": _safe_float(core.get("hybridization_potential"), 0.0),
        "clade_influence_balance": core.get("clade_influence_balance", {}) if isinstance(core.get("clade_influence_balance"), dict) else {},
        "clade_interaction_matrix": core.get("clade_interaction_matrix", {}) if isinstance(core.get("clade_interaction_matrix"), dict) else {},
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "top_action": str(core.get("top_action", "")),
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-40:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    html = """<!doctype html>
<html lang=\"ja\"><head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>NoStall Clade Interaction</title>
  <script src=\"https://cdn.plot.ly/plotly-2.35.2.min.js\"></script>
  <style>
    body { margin:0; font-family:\"Segoe UI\",\"Yu Gothic UI\",sans-serif; background:#f8f8fb; color:#1f2937; }
    .wrap { max-width:1320px; margin:20px auto; padding:0 16px 20px; }
    .card { background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }
    .grid { display:grid; grid-template-columns:1fr; gap:12px; }
    @media (min-width:960px) { .grid { grid-template-columns:1fr 1fr; } }
    pre { white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }
  </style>
</head><body>
  <div class=\"wrap\">
    <div class=\"card\">
      <h2>Clade Interaction</h2>
      <div>source: <code>__SRC_CORE__</code> / <code>__SRC_SUMMARY__</code> / <code>__SRC_HISTORY__</code></div>
      <div>phase: <b id=\"phase\"></b> | top_action: <b id=\"top\"></b></div>
    </div>
    <div class=\"grid\">
      <div class=\"card\"><div id=\"gauge_plot\"></div></div>
      <div class=\"card\"><div id=\"influence_plot\"></div></div>
      <div class=\"card\"><div id=\"matrix_plot\"></div></div>
      <div class=\"card\"><div id=\"trend_plot\"></div></div>
      <div class=\"card\"><h3>Actions</h3><pre id=\"actions\"></pre></div>
      <div class=\"card\"><h3>Summary</h3><pre id=\"summary\"></pre></div>
    </div>
  </div>
<script>
const S = __DATA__;
document.getElementById(\"phase\").textContent = S.interaction_phase || \"\";
document.getElementById(\"top\").textContent = S.top_action || \"\";

Plotly.newPlot(\"gauge_plot\", [
  {type:\"indicator\", mode:\"gauge+number\", value:Number(S.competition_pressure||0), domain:{x:[0,0.24], y:[0,1]}, title:{text:\"Competition\"}, gauge:{axis:{range:[0,1]}}},
  {type:\"indicator\", mode:\"gauge+number\", value:Number(S.cooperation_gain||0), domain:{x:[0.26,0.49], y:[0,1]}, title:{text:\"Cooperation\"}, gauge:{axis:{range:[0,1]}}},
  {type:\"indicator\", mode:\"gauge+number\", value:Number(S.interference_index||0), domain:{x:[0.51,0.74], y:[0,1]}, title:{text:\"Interference\"}, gauge:{axis:{range:[0,1]}}},
  {type:\"indicator\", mode:\"gauge+number\", value:Number(S.hybridization_potential||0), domain:{x:[0.76,1], y:[0,1]}, title:{text:\"Hybridization\"}, gauge:{axis:{range:[0,1]}}}
], {title:\"Clade Interaction Metrics\"}, {responsive:true});

const B = S.clade_influence_balance || {};
const A = B.axis_distribution || {};
Plotly.newPlot(\"influence_plot\", [{
  type:\"scatterpolar\",
  r:[Number(A.exploration_drive||0), Number(A.resource_concentration||0), Number(A.defensive_coherence||0), Number(A.mutation_openness||0)],
  theta:[\"exploration\",\"resource\",\"defensive\",\"mutation\"],
  fill:\"toself\"
}], {title:\"Clade Influence Balance\", polar:{radialaxis:{range:[0,1]}}}, {responsive:true});

const M = S.clade_interaction_matrix || {};
const labels = Array.isArray(M.labels) ? M.labels : [];
const z = Array.isArray(M.matrix) ? M.matrix : [];
Plotly.newPlot(\"matrix_plot\", [{z:z, x:labels, y:labels, type:\"heatmap\", colorscale:\"Viridis\", zmin:0, zmax:1}], {title:\"Clade Interaction Matrix\"}, {responsive:true});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot(\"trend_plot\", [
  {x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.competition_pressure||0)), type:\"scatter\", mode:\"lines+markers\", name:\"competition\"},
  {x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.cooperation_gain||0)), type:\"scatter\", mode:\"lines+markers\", name:\"cooperation\"},
  {x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.interference_index||0)), type:\"scatter\", mode:\"lines+markers\", name:\"interference\"},
  {x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.hybridization_potential||0)), type:\"scatter\", mode:\"lines+markers\", name:\"hybridization\"}
], {title:\"Interaction Trend\"}, {responsive:true});

document.getElementById(\"actions\").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById(\"summary\").textContent = JSON.stringify(S.summary || {}, null, 2);
</script>
</body></html>"""
    return (
        html.replace("__SRC_CORE__", src_core)
        .replace("__SRC_SUMMARY__", src_summary)
        .replace("__SRC_HISTORY__", src_history)
        .replace("__DATA__", data)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Clade Interaction dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_clade_interaction.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_interaction_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_interaction_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_clade_interaction_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_clade_interaction_dashboard.json")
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

    print(f"civilization_clade_interaction_dashboard_html={p_html}")
    print(f"civilization_clade_interaction_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
