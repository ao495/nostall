"""Build dashboard for Civilization Clade-Level Adaptation (60th line)."""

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
        "clade_adaptation_phase": str(core.get("clade_adaptation_phase", "")),
        "clade_adaptation_index": _safe_float(core.get("clade_adaptation_index"), 0.0),
        "clade_divergence_gain": _safe_float(core.get("clade_divergence_gain"), 0.0),
        "clade_count": int(_safe_float(core.get("clade_count"), 0)),
        "clades": core.get("clades", []) if isinstance(core.get("clades"), list) else [],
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
  <title>NoStall Clade-Level Adaptation</title>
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
      <h2>Clade-Level Civilization Adaptation</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id=\"phase\"></b> | clades: <b id=\"cc\"></b> | adaptation: <b id=\"ai\"></b> | divergence_gain: <b id=\"dg\"></b></div>
    </div>
    <div class=\"grid\">
      <div class=\"card\"><div id=\"main_plot\"></div></div>
      <div class=\"card\"><div id=\"policy_plot\"></div></div>
      <div class=\"card\"><div id=\"profile_plot\"></div></div>
      <div class=\"card\"><div id=\"trend_plot\"></div></div>
      <div class=\"card\"><h3>Actions</h3><pre id=\"actions\"></pre></div>
      <div class=\"card\"><h3>Clades</h3><pre id=\"clades\"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById(\"phase\").textContent = S.clade_adaptation_phase || \"\";
document.getElementById(\"cc\").textContent = String(S.clade_count || 0);
document.getElementById(\"ai\").textContent = Number(S.clade_adaptation_index||0).toFixed(4);
document.getElementById(\"dg\").textContent = Number(S.clade_divergence_gain||0).toFixed(4);

Plotly.newPlot(\"main_plot\", [
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.clade_adaptation_index||0), domain:{{x:[0,0.48], y:[0,1]}}, title:{{text:\"Clade Adaptation Index\"}}, gauge:{{axis:{{range:[0,1]}}}}}},
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.clade_divergence_gain||0), domain:{{x:[0.52,1], y:[0,1]}}, title:{{text:\"Clade Divergence Gain\"}}, gauge:{{axis:{{range:[0,1]}}}}}}
], {{title:\"Clade Adaptation Overview\"}}, {{responsive:true}});

const C = Array.isArray(S.clades) ? S.clades : [];
Plotly.newPlot(\"policy_plot\", [
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.policy_bias||{{}}).explore_bias)||0)), type:\"bar\", name:\"explore\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.policy_bias||{{}}).stabilize_bias)||0)), type:\"bar\", name:\"stabilize\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.policy_bias||{{}}).resource_bias)||0)), type:\"bar\", name:\"resource\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.policy_bias||{{}}).mutation_bias)||0)), type:\"bar\", name:\"mutation\"}}
], {{title:\"Policy Bias by Clade\", barmode:\"group\", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

Plotly.newPlot(\"profile_plot\", [
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.profile||{{}}).avg_speciation)||0)), type:\"bar\", name:\"avg_speciation\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.profile||{{}}).avg_extinction_risk)||0)), type:\"bar\", name:\"avg_ext_risk\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.profile||{{}}).avg_pressure)||0)), type:\"bar\", name:\"avg_pressure\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(((c.profile||{{}}).avg_fitness)||0)), type:\"bar\", name:\"avg_fitness\"}}
], {{title:\"Clade Profiles\", barmode:\"group\", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot(\"trend_plot\", [
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.clade_adaptation_index||0)), type:\"scatter\", mode:\"lines+markers\", name:\"adaptation\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.clade_divergence_gain||0)), type:\"scatter\", mode:\"lines+markers\", name:\"divergence_gain\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.clade_count||0)), type:\"scatter\", mode:\"lines+markers\", name:\"clade_count\"}}
], {{title:\"Clade Adaptation Trend\"}}, {{responsive:true}});

document.getElementById(\"actions\").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById(\"clades\").textContent = JSON.stringify(S.clades || [], null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Clade-Level Adaptation dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_clade_adaptation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_clade_adaptation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_clade_adaptation_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_clade_adaptation_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_clade_adaptation_dashboard.json")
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

    print(f"civilization_clade_adaptation_dashboard_html={p_html}")
    print(f"civilization_clade_adaptation_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
