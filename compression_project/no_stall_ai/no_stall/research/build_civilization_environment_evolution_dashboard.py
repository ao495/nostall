"""Build dashboard for Civilization Environment Evolution (58th line)."""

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
        "environment_evolution_phase": str(core.get("environment_evolution_phase", "")),
        "environment_count": int(_safe_float(core.get("environment_count"), 0)),
        "delta_amplification": _safe_float(core.get("delta_amplification"), 0.0),
        "environment_evolution_index": _safe_float(core.get("environment_evolution_index"), 0.0),
        "environment_speciation_score": _safe_float(core.get("environment_speciation_score"), 0.0),
        "environment_extinction_risk": _safe_float(core.get("environment_extinction_risk"), 0.0),
        "multiworld_resilience": _safe_float(core.get("multiworld_resilience"), 0.0),
        "evolution_energy": _safe_float(core.get("evolution_energy"), 0.0),
        "environment_rows": core.get("environment_rows", []) if isinstance(core.get("environment_rows"), list) else [],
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
  <title>NoStall Environment Evolution</title>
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
      <h2>Civilization Environment Evolution</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id=\"phase\"></b> | EEI: <b id=\"eei\"></b> | speciation: <b id=\"sp\"></b> | extinction: <b id=\"er\"></b> | resilience: <b id=\"mr\"></b></div>
    </div>
    <div class=\"grid\">
      <div class=\"card\"><div id=\"main_plot\"></div></div>
      <div class=\"card\"><div id=\"vector_plot\"></div></div>
      <div class=\"card\"><div id=\"trait_heat\"></div></div>
      <div class=\"card\"><div id=\"trend_plot\"></div></div>
      <div class=\"card\"><h3>Actions</h3><pre id=\"actions\"></pre></div>
      <div class=\"card\"><h3>Summary</h3><pre id=\"summary\"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById(\"phase\").textContent = S.environment_evolution_phase || \"\";
document.getElementById(\"eei\").textContent = Number(S.environment_evolution_index||0).toFixed(4);
document.getElementById(\"sp\").textContent = Number(S.environment_speciation_score||0).toFixed(4);
document.getElementById(\"er\").textContent = Number(S.environment_extinction_risk||0).toFixed(4);
document.getElementById(\"mr\").textContent = Number(S.multiworld_resilience||0).toFixed(4);

Plotly.newPlot(\"main_plot\", [
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.environment_evolution_index||0), domain:{{x:[0,0.24], y:[0,1]}}, title:{{text:\"EEI\"}}, gauge:{{axis:{{range:[0,1]}}}}}},
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.environment_speciation_score||0), domain:{{x:[0.26,0.49], y:[0,1]}}, title:{{text:\"Speciation\"}}, gauge:{{axis:{{range:[0,1]}}}}}},
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.environment_extinction_risk||0), domain:{{x:[0.51,0.74], y:[0,1]}}, title:{{text:\"Extinction Risk\"}}, gauge:{{axis:{{range:[0,1]}}}}}},
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.multiworld_resilience||0), domain:{{x:[0.76,1], y:[0,1]}}, title:{{text:\"Resilience\"}}, gauge:{{axis:{{range:[0,1]}}}}}}
], {{title:\"Environment Evolution Overview\"}}, {{responsive:true}});

const rows = Array.isArray(S.environment_rows) ? S.environment_rows : [];
Plotly.newPlot(\"vector_plot\", [
  {{x:rows.map(r=>String(r.environment||\"\")), y:rows.map(r=>Number((r.evolution_vector||{{}}).signal||0)), type:\"bar\", name:\"signal\"}},
  {{x:rows.map(r=>String(r.environment||\"\")), y:rows.map(r=>Number((r.evolution_vector||{{}}).constraint||0)), type:\"bar\", name:\"constraint\"}},
  {{x:rows.map(r=>String(r.environment||\"\")), y:rows.map(r=>Number((r.evolution_vector||{{}}).delta||0)), type:\"bar\", name:\"delta\"}}
], {{title:\"Evolution Vectors by Environment\", barmode:\"group\", yaxis:{{range:[-1,1]}}}}, {{responsive:true}});

const keys = [\"physical\",\"resource\",\"communication\",\"cognitive\",\"social\",\"noise\"];
const z = rows.map(r => keys.map(k => Number(((r.evolved_traits||{{}})[k])||0)));
Plotly.newPlot(\"trait_heat\", [{{z:z, x:keys, y:rows.map(r=>String(r.environment||\"\")), type:\"heatmap\", colorscale:\"Turbo\", zmin:0, zmax:1}}], {{title:\"Evolved Trait Heatmap\"}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot(\"trend_plot\", [
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.environment_evolution_index||0)), type:\"scatter\", mode:\"lines+markers\", name:\"EEI\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.environment_speciation_score||0)), type:\"scatter\", mode:\"lines+markers\", name:\"speciation\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.environment_extinction_risk||0)), type:\"scatter\", mode:\"lines+markers\", name:\"extinction\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.multiworld_resilience||0)), type:\"scatter\", mode:\"lines+markers\", name:\"resilience\"}}
], {{title:\"Environment Evolution Trend\"}}, {{responsive:true}});

document.getElementById(\"actions\").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById(\"summary\").textContent = JSON.stringify(S.summary || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Environment Evolution dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_environment_evolution.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_environment_evolution_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_environment_evolution_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_environment_evolution_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_environment_evolution_dashboard.json")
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

    print(f"civilization_environment_evolution_dashboard_html={p_html}")
    print(f"civilization_environment_evolution_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
