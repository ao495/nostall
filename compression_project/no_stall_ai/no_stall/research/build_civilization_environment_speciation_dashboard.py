"""Build dashboard for Civilization Environment Speciation (59th line)."""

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
        "environment_speciation_phase": str(core.get("environment_speciation_phase", "")),
        "phase_58_context": str(core.get("phase_58_context", "")),
        "speciation_index": _safe_float(core.get("speciation_index"), 0.0),
        "trait_split_strength": _safe_float(core.get("trait_split_strength"), 0.0),
        "lineage_distance": _safe_float(core.get("lineage_distance"), 0.0),
        "environment_clade_count": int(_safe_float(core.get("environment_clade_count"), 0)),
        "clades": core.get("clades", []) if isinstance(core.get("clades"), list) else [],
        "pairwise_lineage_distance": core.get("pairwise_lineage_distance", []) if isinstance(core.get("pairwise_lineage_distance"), list) else [],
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
  <title>NoStall Environment Speciation</title>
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
      <h2>Civilization Environment Speciation</h2>
      <div>source: <code>{src_core}</code> / <code>{src_summary}</code> / <code>{src_history}</code></div>
      <div>phase: <b id=\"phase\"></b> (from58: <b id=\"ctx58\"></b>) | clades: <b id=\"cc\"></b> | speciation: <b id=\"si\"></b> | split: <b id=\"ts\"></b> | lineage: <b id=\"ld\"></b></div>
    </div>
    <div class=\"grid\">
      <div class=\"card\"><div id=\"main_plot\"></div></div>
      <div class=\"card\"><div id=\"clade_plot\"></div></div>
      <div class=\"card\"><div id=\"pair_plot\"></div></div>
      <div class=\"card\"><div id=\"trend_plot\"></div></div>
      <div class=\"card\"><h3>Actions</h3><pre id=\"actions\"></pre></div>
      <div class=\"card\"><h3>Clades</h3><pre id=\"clades\"></pre></div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById(\"phase\").textContent = S.environment_speciation_phase || \"\";
document.getElementById(\"ctx58\").textContent = S.phase_58_context || \"\";
document.getElementById(\"cc\").textContent = String(S.environment_clade_count || 0);
document.getElementById(\"si\").textContent = Number(S.speciation_index||0).toFixed(4);
document.getElementById(\"ts\").textContent = Number(S.trait_split_strength||0).toFixed(4);
document.getElementById(\"ld\").textContent = Number(S.lineage_distance||0).toFixed(4);

Plotly.newPlot(\"main_plot\", [
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.speciation_index||0), domain:{{x:[0,0.32], y:[0,1]}}, title:{{text:\"Speciation Index\"}}, gauge:{{axis:{{range:[0,1]}}}}}},
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.trait_split_strength||0), domain:{{x:[0.34,0.66], y:[0,1]}}, title:{{text:\"Trait Split\"}}, gauge:{{axis:{{range:[0,1]}}}}}},
  {{type:\"indicator\", mode:\"gauge+number\", value:Number(S.lineage_distance||0), domain:{{x:[0.68,1], y:[0,1]}}, title:{{text:\"Lineage Distance\"}}, gauge:{{axis:{{range:[0,1]}}}}}}
], {{title:\"Speciation Overview\"}}, {{responsive:true}});

const C = Array.isArray(S.clades) ? S.clades : [];
Plotly.newPlot(\"clade_plot\", [
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(c.member_count||0)), type:\"bar\", name:\"members\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(c.avg_speciation||0)), type:\"bar\", name:\"avg_speciation\"}},
  {{x:C.map(c=>String(c.clade_id||\"\")), y:C.map(c=>Number(c.avg_extinction_risk||0)), type:\"bar\", name:\"avg_ext_risk\"}}
], {{title:\"Clade Composition\", barmode:\"group\", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const P = Array.isArray(S.pairwise_lineage_distance) ? S.pairwise_lineage_distance : [];
Plotly.newPlot(\"pair_plot\", [{{
  x: P.map(p=>`${{p.a}} -> ${{p.b}}`),
  y: P.map(p=>Number(p.distance||0)),
  type:\"bar\",
  marker:{{color:\"#2563eb\"}}
}}], {{title:\"Pairwise Lineage Distance\", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const H = Array.isArray(S.history) ? S.history : [];
Plotly.newPlot(\"trend_plot\", [
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.speciation_index||0)), type:\"scatter\", mode:\"lines+markers\", name:\"speciation_index\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.trait_split_strength||0)), type:\"scatter\", mode:\"lines+markers\", name:\"trait_split\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.lineage_distance||0)), type:\"scatter\", mode:\"lines+markers\", name:\"lineage_distance\"}},
  {{x:H.map(r=>String(r.timestamp||\"\")), y:H.map(r=>Number(r.environment_clade_count||0)), type:\"scatter\", mode:\"lines+markers\", name:\"clade_count\"}}
], {{title:\"Speciation Trend\"}}, {{responsive:true}});

document.getElementById(\"actions\").textContent = JSON.stringify(S.actions || [], null, 2);
document.getElementById(\"clades\").textContent = JSON.stringify(S.clades || [], null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Civilization Environment Speciation dashboard.")
    parser.add_argument("--core-json", default="no_stall/research/civilization_environment_speciation.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_environment_speciation_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_environment_speciation_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_environment_speciation_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_environment_speciation_dashboard.json")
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

    print(f"civilization_environment_speciation_dashboard_html={p_html}")
    print(f"civilization_environment_speciation_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
