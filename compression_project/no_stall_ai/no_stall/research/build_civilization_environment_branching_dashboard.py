"""Build dashboard for Civilization Environment Branching (57th line)."""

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
        "environment_branching_phase": str(core.get("environment_branching_phase", "")),
        "branch_count": int(_safe_float(core.get("branch_count"), 0)),
        "environment_branch_rows": core.get("environment_branch_rows", []) if isinstance(core.get("environment_branch_rows"), list) else [],
        "civilization_scores_by_branch": core.get("civilization_scores_by_branch", {}) if isinstance(core.get("civilization_scores_by_branch"), dict) else {},
        "civilization_best_environment": core.get("civilization_best_environment", {}) if isinstance(core.get("civilization_best_environment"), dict) else {},
        "environment_branching_index": _safe_float(core.get("environment_branching_index"), 0.0),
        "trajectory_divergence": _safe_float(core.get("trajectory_divergence"), 0.0),
        "branch_stability": _safe_float(core.get("branch_stability"), 0.0),
        "actions": core.get("actions", []) if isinstance(core.get("actions"), list) else [],
        "summary": summary if isinstance(summary, dict) else {},
        "history": history_rows[-40:],
    }


def render_html(payload: Dict[str, Any], src_core: str, src_summary: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang=\"ja\"><head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>NoStall Environment Branching</title>
  <script src=\"https://cdn.plot.ly/plotly-2.35.2.min.js\"></script>
  <style>
    body {{ margin:0; font-family:\"Segoe UI\",\"Yu Gothic UI\",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1320px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
  </style>
</head><body>
  <div class=\"wrap\">
    <div class=\"card\">
      <h2>Civilization Environment Branching & Evolution</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id=\"phase\"></b> | branches: <b id=\"bc\"></b> | branching_index: <b id=\"bi\"></b> | divergence: <b id=\"td\"></b> | stability: <b id=\"bs\"></b></div>
    </div>
    <div class=\"grid\">
      <div class=\"card\"><div id=\"main_plot\"></div></div>
      <div class=\"card\"><div id=\"branch_plot\"></div></div>
      <div class=\"card\"><div id=\"score_heat\"></div></div>
      <div class=\"card\"><div id=\"trend_plot\"></div></div>
      <div class=\"card\"><h3>Best Environment by Civilization</h3><pre id=\"best_map\"></pre></div>
      <div class=\"card\"><h3>Actions</h3><pre id=\"actions\"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById(\"phase\").textContent = S.environment_branching_phase || \"\";
document.getElementById(\"bc\").textContent = String(S.branch_count || 0);
document.getElementById(\"bi\").textContent = Number(S.environment_branching_index||0).toFixed(4);
document.getElementById(\"td\").textContent = Number(S.trajectory_divergence||0).toFixed(4);
document.getElementById(\"bs\").textContent = Number(S.branch_stability||0).toFixed(4);

Plotly.newPlot(\"main_plot\", [
  {{
    type:\"indicator\", mode:\"gauge+number\", value:Number(S.environment_branching_index||0),
    domain:{{x:[0,0.32], y:[0,1]}}, title:{{text:\"Branching Index\"}}, gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:\"indicator\", mode:\"gauge+number\", value:Number(S.trajectory_divergence||0),
    domain:{{x:[0.34,0.66], y:[0,1]}}, title:{{text:\"Trajectory Divergence\"}}, gauge:{{axis:{{range:[0,1]}}}}
  }},
  {{
    type:\"indicator\", mode:\"gauge+number\", value:Number(S.branch_stability||0),
    domain:{{x:[0.68,1], y:[0,1]}}, title:{{text:\"Branch Stability\"}}, gauge:{{axis:{{range:[0,1]}}}}
  }}
], {{title:\"Environment Branching Status\"}}, {{responsive:true}});

const rows = Array.isArray(S.environment_branch_rows) ? S.environment_branch_rows : [];
Plotly.newPlot(\"branch_plot\", [
  {{x:rows.map(r=>String(r.environment||\"\")), y:rows.map(r=>Number(r.constraint_pressure||0)), type:\"bar\", name:\"constraint_pressure\"}},
  {{x:rows.map(r=>String(r.environment||\"\")), y:rows.map(r=>Number(r.avg_fitness||0)), type:\"bar\", name:\"avg_fitness\"}},
  {{x:rows.map(r=>String(r.environment||\"\")), y:rows.map(r=>Number(r.fitness_spread||0)), type:\"bar\", name:\"fitness_spread\"}}
], {{title:\"Branch Pressure / Fitness\", barmode:\"group\", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const scoreMap = S.civilization_scores_by_branch || {{}};
const envs = Object.keys(scoreMap);
const civSet = new Set();
envs.forEach(e => Object.keys(scoreMap[e]||{{}}).forEach(c => civSet.add(c)));
const civs = Array.from(civSet);
const z = envs.map(e => civs.map(c => Number((scoreMap[e]||{{}})[c]||0)));
Plotly.newPlot(\"score_heat\", [{{z:z, x:civs, y:envs, type:\"heatmap\", colorscale:\"Viridis\", zmin:0, zmax:1}}], {{title:\"Fitness by Civilization × Branch\"}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot(\"trend_plot\", [
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.environment_branching_index||0)), type:\"scatter\", mode:\"lines+markers\", name:\"branching_index\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.trajectory_divergence||0)), type:\"scatter\", mode:\"lines+markers\", name:\"divergence\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.branch_stability||0)), type:\"scatter\", mode:\"lines+markers\", name:\"stability\"}}
], {{title:\"Branching Trend\"}}, {{responsive:true}});

document.getElementById(\"best_map\").textContent = JSON.stringify(S.civilization_best_environment || {{}}, null, 2);
document.getElementById(\"actions\").textContent = JSON.stringify(S.actions || [], null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Environment Branching dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_environment_branching.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_environment_branching_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_environment_branching_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_environment_branching_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_environment_branching_dashboard.json")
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

    print(f"civilization_environment_branching_dashboard_html={p_html}")
    print(f"civilization_environment_branching_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
