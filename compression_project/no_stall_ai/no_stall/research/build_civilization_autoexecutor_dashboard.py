"""Build dashboard for Civilization Auto-Executor (40th line)."""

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


def build_payload(output: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "timestamp": str(output.get("timestamp", "")),
        "executor_phase": str(output.get("executor_phase", "Hold")),
        "executor_mix_before": output.get("executor_mix_before", {}) if isinstance(output.get("executor_mix_before"), dict) else {},
        "executor_mix_after": output.get("executor_mix_after", {}) if isinstance(output.get("executor_mix_after"), dict) else {},
        "executor_actions": output.get("executor_actions", {}) if isinstance(output.get("executor_actions"), dict) else {},
        "risk_level": str(output.get("risk_level", "Mid")),
        "kernel_status": output.get("kernel_status", {}) if isinstance(output.get("kernel_status"), dict) else {},
        "expected_ci_gain": round(_safe_float(output.get("expected_ci_gain"), 0.0), 4),
        "autonomy_level": int(_safe_float(output.get("autonomy_level"), 1)),
        "history_tail": history[-20:],
    }


def render_html(payload: Dict[str, Any], src_output: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Auto-Executor</title>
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
      <h2>Civilization Auto-Executor</h2>
      <div>source: <code>{src_output}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | autonomy_level: <b id="auto"></b> | risk_level: <b id="risk"></b></div>
      <div>expected_ci_gain: <b id="ci_gain"></b> | kernel_passed: <b id="kernel"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="mix_plot"></div></div>
      <div class="card"><div id="actions_plot"></div></div>
      <div class="card"><div id="autonomy_plot"></div></div>
      <div class="card"><div id="history_plot"></div></div>
      <div class="card">
        <h3>Kernel Status</h3>
        <pre id="kernel_detail"></pre>
      </div>
      <div class="card">
        <h3>Executor Actions</h3>
        <pre id="action_detail"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const B = S.executor_mix_before || {{}};
const A = S.executor_mix_after || {{}};
const K = S.kernel_status || {{}};
const E = S.executor_actions || {{}};
document.getElementById("phase").textContent = S.executor_phase || "";
document.getElementById("auto").textContent = String(S.autonomy_level || 1);
document.getElementById("risk").textContent = S.risk_level || "";
document.getElementById("ci_gain").textContent = Number(S.expected_ci_gain || 0).toFixed(4);
document.getElementById("kernel").textContent = String(Boolean(K.passed));

Plotly.newPlot("mix_plot", [
  {{x:["navigation","insight","generation","stability"], y:[Number(B.navigation||0),Number(B.insight||0),Number(B.generation||0),Number(B.stability||0)], type:"bar", name:"before"}},
  {{x:["navigation","insight","generation","stability"], y:[Number(A.navigation||0),Number(A.insight||0),Number(A.generation||0),Number(A.stability||0)], type:"bar", name:"after"}}
], {{title:"Executor Mix Before/After", barmode:"group", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

const md = (E.adjust_mix || {{}});
const sd = (E.adjust_steering || {{}});
Plotly.newPlot("actions_plot", [
  {{x:["mix_priority","mix_novelty","mix_repair"], y:[Number(md.priority||0),Number(md.novelty||0),Number(md.repair||0)], type:"bar", name:"mix_delta"}},
  {{x:["steer_signal","steer_constraint","steer_delta"], y:[Number(sd.signal||0),Number(sd.constraint||0),Number(sd.delta||0)], type:"bar", name:"steering_delta"}},
  {{x:["generation_delta"], y:[Number(E.adjust_generation||0)], type:"bar", name:"generation"}}
], {{title:"Executor Action Vector"}}, {{responsive:true}});

Plotly.newPlot("autonomy_plot", [{{
  type: "indicator",
  mode: "gauge+number",
  value: Number(S.autonomy_level || 1),
  gauge: {{ axis: {{ range: [1,5] }}, bar: {{ color: "#1f5b8f" }} }},
  title: {{ text: "Autonomy Level" }}
}}], {{ margin: {{ l: 20, r: 20, t: 40, b: 20 }} }}, {{ responsive: true }});

const H = Array.isArray(S.history_tail) ? S.history_tail : [];
Plotly.newPlot("history_plot", [
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.expected_ci_gain||0)), type:"scatter", mode:"lines+markers", name:"expected_ci_gain"}},
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.autonomy_level||0)), type:"scatter", mode:"lines+markers", name:"autonomy_level"}}
], {{title:"Executor Trend"}}, {{responsive:true}});

document.getElementById("kernel_detail").textContent = JSON.stringify(K, null, 2);
document.getElementById("action_detail").textContent = JSON.stringify(E, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Auto-Executor dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_autoexecutor_output.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_autoexecutor_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_autoexecutor_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_autoexecutor_dashboard.json")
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

    print(f"civilization_autoexecutor_dashboard_html={p_html}")
    print(f"civilization_autoexecutor_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
