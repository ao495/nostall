"""Build dashboard for Civilization Auto-Feedback (41st line)."""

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
        "feedback_phase": str(output.get("feedback_phase", "Evaluate")),
        "score_overall": round(_safe_float(output.get("score_overall"), 0.0), 4),
        "feedback_weights": output.get("feedback_weights", {}) if isinstance(output.get("feedback_weights"), dict) else {},
        "correction_vector": output.get("correction_vector", {}) if isinstance(output.get("correction_vector"), dict) else {},
        "reinforcement_signal": round(_safe_float(output.get("reinforcement_signal"), 0.0), 4),
        "requires_reset": bool(output.get("requires_reset", False)),
        "expected_ci_shift_next": round(_safe_float(output.get("expected_ci_shift_next"), 0.0), 4),
        "kernel_passed": bool(output.get("kernel_passed", False)),
        "kernel_fail_streak": int(_safe_float(output.get("kernel_fail_streak"), 0)),
        "source_snapshot": output.get("source_snapshot", {}) if isinstance(output.get("source_snapshot"), dict) else {},
        "history_tail": history[-20:],
    }


def render_html(payload: Dict[str, Any], src_output: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Auto-Feedback</title>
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
      <h2>Civilization Auto-Feedback</h2>
      <div>source: <code>{src_output}</code> / <code>{src_history}</code></div>
      <div>phase: <b id="phase"></b> | score: <b id="score"></b> | reset: <b id="reset"></b></div>
      <div>kernel_passed: <b id="kernel"></b> | fail_streak: <b id="streak"></b> | expected_next_ci_shift: <b id="next_ci"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="score_gauge"></div></div>
      <div class="card"><div id="weights_plot"></div></div>
      <div class="card"><div id="correction_plot"></div></div>
      <div class="card"><div id="history_plot"></div></div>
      <div class="card">
        <h3>Source Snapshot</h3>
        <pre id="snapshot"></pre>
      </div>
      <div class="card">
        <h3>Correction Vector</h3>
        <pre id="correction_json"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const W = S.feedback_weights || {{}};
const C = S.correction_vector || {{}};
const M = C.mix_adjust || {{}};
const ST = C.steering_adjust || {{}};
document.getElementById("phase").textContent = S.feedback_phase || "";
document.getElementById("score").textContent = Number(S.score_overall || 0).toFixed(4);
document.getElementById("reset").textContent = String(Boolean(S.requires_reset));
document.getElementById("kernel").textContent = String(Boolean(S.kernel_passed));
document.getElementById("streak").textContent = String(S.kernel_fail_streak || 0);
document.getElementById("next_ci").textContent = Number(S.expected_ci_shift_next || 0).toFixed(4);

Plotly.newPlot("score_gauge", [{{
  type:"indicator",
  mode:"gauge+number",
  value:Number(S.score_overall||0),
  number:{{valueformat:".4f"}},
  gauge:{{axis:{{range:[0,1]}}, bar:{{color:"#2563eb"}}}},
  title:{{text:"Feedback Overall Score"}}
}}], {{margin:{{l:20,r:20,t:40,b:20}}}}, {{responsive:true}});

Plotly.newPlot("weights_plot", [{{
  x:["causality","decision","consensus","execution"],
  y:[Number(W.causality||0),Number(W.decision||0),Number(W.consensus||0),Number(W.execution||0)],
  type:"bar",
  marker:{{color:"#0ea5e9"}}
}}], {{title:"Feedback Weights", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

Plotly.newPlot("correction_plot", [
  {{x:["mix_priority","mix_novelty","mix_repair"], y:[Number(M.priority||0),Number(M.novelty||0),Number(M.repair||0)], type:"bar", name:"mix_adjust"}},
  {{x:["steer_signal","steer_constraint","steer_delta"], y:[Number(ST.signal||0),Number(ST.constraint||0),Number(ST.delta||0)], type:"bar", name:"steering_adjust"}},
  {{x:["generation_adjust","reinforcement_signal"], y:[Number(C.generation_adjust||0),Number(S.reinforcement_signal||0)], type:"bar", name:"other"}}
], {{title:"Correction / Reinforcement"}}, {{responsive:true}});

const H = Array.isArray(S.history_tail) ? S.history_tail : [];
Plotly.newPlot("history_plot", [
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.score_overall||0)), type:"scatter", mode:"lines+markers", name:"score_overall"}},
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.expected_ci_shift_next||0)), type:"scatter", mode:"lines+markers", name:"expected_ci_shift_next"}}
], {{title:"Auto-Feedback Trend"}}, {{responsive:true}});

document.getElementById("snapshot").textContent = JSON.stringify(S.source_snapshot || {{}}, null, 2);
document.getElementById("correction_json").textContent = JSON.stringify(C, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Auto-Feedback dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_autofeedback_output.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_autofeedback_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_autofeedback_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_autofeedback_dashboard.json")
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

    print(f"civilization_autofeedback_dashboard_html={p_html}")
    print(f"civilization_autofeedback_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
