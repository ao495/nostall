"""Build dashboard for Civilization Adaptive-Loop Supervisor (42nd line)."""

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


def build_payload(out: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "timestamp": str(out.get("timestamp", "")),
        "loop_phase": str(out.get("loop_phase", "Corrective")),
        "homeostasis_score": round(_safe_float(out.get("homeostasis_score"), 0.0), 4),
        "cycle_health": out.get("cycle_health", {}) if isinstance(out.get("cycle_health"), dict) else {},
        "cycle_trend": out.get("cycle_trend", {}) if isinstance(out.get("cycle_trend"), dict) else {},
        "global_adjust_vector": out.get("global_adjust_vector", {}) if isinstance(out.get("global_adjust_vector"), dict) else {},
        "prediction": out.get("prediction", {}) if isinstance(out.get("prediction"), dict) else {},
        "requires_kernel_repair": bool(out.get("requires_kernel_repair", False)),
        "requires_policy_shift": bool(out.get("requires_policy_shift", False)),
        "requires_executor_throttle": bool(out.get("requires_executor_throttle", False)),
        "history_tail": history[-20:],
    }


def render_html(payload: Dict[str, Any], src_output: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Adaptive-Loop</title>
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
      <h2>Civilization Adaptive-Loop Supervisor</h2>
      <div>source: <code>{src_output}</code> / <code>{src_history}</code></div>
      <div>loop_phase: <b id="phase"></b> | homeostasis_score: <b id="score"></b></div>
      <div>kernel_repair: <b id="krep"></b> | policy_shift: <b id="pshift"></b> | executor_throttle: <b id="ethr"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="score_gauge"></div></div>
      <div class="card"><div id="health_radar"></div></div>
      <div class="card"><div id="trend_plot"></div></div>
      <div class="card"><div id="adjust_plot"></div></div>
      <div class="card"><div id="predict_plot"></div></div>
      <div class="card">
        <h3>Global Adjust Vector</h3>
        <pre id="adjust_json"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const H = S.cycle_health || {{}};
const T = S.cycle_trend || {{}};
const A = S.global_adjust_vector || {{}};
const P = S.prediction || {{}};
const M = A.mix || {{}};
const ST = A.steering || {{}};

document.getElementById("phase").textContent = S.loop_phase || "";
document.getElementById("score").textContent = Number(S.homeostasis_score || 0).toFixed(4);
document.getElementById("krep").textContent = String(Boolean(S.requires_kernel_repair));
document.getElementById("pshift").textContent = String(Boolean(S.requires_policy_shift));
document.getElementById("ethr").textContent = String(Boolean(S.requires_executor_throttle));

Plotly.newPlot("score_gauge", [{{
  type:"indicator", mode:"gauge+number", value:Number(S.homeostasis_score||0),
  number:{{valueformat:".4f"}},
  gauge:{{axis:{{range:[0,1]}}, bar:{{color:"#2563eb"}}}},
  title:{{text:"Homeostasis Score"}}
}}], {{margin:{{l:20,r:20,t:40,b:20}}}}, {{responsive:true}});

Plotly.newPlot("health_radar", [{{
  type:"scatterpolar",
  r:[Number(H.decision||0),Number(H.execution||0),Number(H.causality||0),Number(H.alignment||0),Number(H.consensus||0)],
  theta:["decision","execution","causality","alignment","consensus"],
  fill:"toself"
}}], {{title:"Cycle Health Radar", polar:{{radialaxis:{{visible:true,range:[0,1]}}}}}}, {{responsive:true}});

const hist = Array.isArray(S.history_tail) ? S.history_tail : [];
Plotly.newPlot("trend_plot", [
  {{x:hist.map((_,i)=>i+1), y:hist.map(x=>Number(x.homeostasis_score||0)), type:"scatter", mode:"lines+markers", name:"homeostasis"}},
  {{x:hist.map((_,i)=>i+1), y:hist.map(x=>Number(x.trend_rate||0)), type:"scatter", mode:"lines+markers", name:"trend_rate"}}
], {{title:"Loop Trend"}}, {{responsive:true}});

Plotly.newPlot("adjust_plot", [
  {{x:["mix_priority","mix_novelty","mix_repair"], y:[Number(M.priority||0),Number(M.novelty||0),Number(M.repair||0)], type:"bar", name:"mix"}},
  {{x:["steer_signal","steer_constraint","steer_delta"], y:[Number(ST.signal||0),Number(ST.constraint||0),Number(ST.delta||0)], type:"bar", name:"steering"}},
  {{x:["generation","risk_limit"], y:[Number(A.generation||0),Number(A.risk_limit||0)], type:"bar", name:"other"}}
], {{title:"Global Adjust Vector"}}, {{responsive:true}});

Plotly.newPlot("predict_plot", [{{
  x:["ci_next","risk"],
  y:[Number(P.ci_next||0), Number(P.risk||0)],
  type:"bar",
  marker:{{color:["#16a34a","#ef4444"]}}
}}], {{title:`Prediction (mode=${{String(P.expected_mode||"")}})`}}, {{responsive:true}});

document.getElementById("adjust_json").textContent = JSON.stringify(A, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Adaptive-Loop dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_adaptive_loop_output.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_adaptive_loop_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_adaptive_loop_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_adaptive_loop_dashboard.json")
    args = parser.parse_args()

    out = _read_json(Path(args.output_json))
    hist = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(out, hist)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.output_json, args.history_jsonl), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_adaptive_loop_dashboard_html={p_html}")
    print(f"civilization_adaptive_loop_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
