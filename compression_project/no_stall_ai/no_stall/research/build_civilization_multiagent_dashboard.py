"""Build dashboard for Civilization Multi-Agent Synthesizer (39th line)."""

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


def build_payload(output: Dict[str, Any], consensus: Dict[str, Any], history: List[Dict[str, Any]]) -> Dict[str, Any]:
    return {
        "timestamp": str(output.get("timestamp", "")),
        "agents": output.get("agents", {}) if isinstance(output.get("agents"), dict) else {},
        "weights": output.get("weights", {}) if isinstance(output.get("weights"), dict) else {},
        "synthesized_action": output.get("synthesized_action", {}) if isinstance(output.get("synthesized_action"), dict) else {},
        "synthesis_score": round(_safe_float(output.get("synthesis_score"), 0.0), 4),
        "conflict_level": round(_safe_float(output.get("conflict_level"), 0.0), 4),
        "kernel_passed": bool(output.get("kernel_passed", False)),
        "reasoning": output.get("reasoning", []) if isinstance(output.get("reasoning"), list) else [],
        "consensus_factor": round(_safe_float(consensus.get("consensus_factor"), 0.0), 4),
        "dominant_agent": str(consensus.get("dominant_agent", "")),
        "suggested_resolution": str(consensus.get("suggested_resolution", "")),
        "conflict_matrix": consensus.get("conflict_matrix", {}) if isinstance(consensus.get("conflict_matrix"), dict) else {},
        "history_tail": history[-20:],
    }


def render_html(payload: Dict[str, Any], src_output: str, src_consensus: str, src_history: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Multi-Agent</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1320px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    ul {{ margin:8px 0 0 16px; }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Multi-Agent Synthesizer</h2>
      <div>source: <code>{src_output}</code> / <code>{src_consensus}</code> / <code>{src_history}</code></div>
      <div>synthesis_score: <b id="score"></b> | conflict_level: <b id="conflict"></b> | kernel_passed: <b id="kernel"></b></div>
      <div>dominant_agent: <b id="dominant"></b> | consensus_factor: <b id="consensus"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="agent_mix_plot"></div></div>
      <div class="card"><div id="agent_steer_plot"></div></div>
      <div class="card"><div id="synth_plot"></div></div>
      <div class="card"><div id="history_plot"></div></div>
      <div class="card"><div id="conflict_heatmap"></div></div>
      <div class="card">
        <h3>Reasoning / Resolution</h3>
        <pre id="reasoning"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("score").textContent = Number(S.synthesis_score || 0).toFixed(4);
document.getElementById("conflict").textContent = Number(S.conflict_level || 0).toFixed(4);
document.getElementById("kernel").textContent = String(Boolean(S.kernel_passed));
document.getElementById("dominant").textContent = S.dominant_agent || "";
document.getElementById("consensus").textContent = Number(S.consensus_factor || 0).toFixed(4);

const agents = S.agents || {{}};
const names = Object.keys(agents);
const mixRepair = names.map(n => Number((((agents[n]||{{}}).mix_delta||{{}}).repair)||0));
const mixNov = names.map(n => Number((((agents[n]||{{}}).mix_delta||{{}}).novelty)||0));
const mixPri = names.map(n => Number((((agents[n]||{{}}).mix_delta||{{}}).priority)||0));
Plotly.newPlot("agent_mix_plot", [
  {{x:names, y:mixPri, type:"bar", name:"priority"}},
  {{x:names, y:mixNov, type:"bar", name:"novelty"}},
  {{x:names, y:mixRepair, type:"bar", name:"repair"}}
], {{title:"Agent Mix Deltas", barmode:"group"}}, {{responsive:true}});

const stSignal = names.map(n => Number((((agents[n]||{{}}).steering_delta||{{}}).signal)||0));
const stConstraint = names.map(n => Number((((agents[n]||{{}}).steering_delta||{{}}).constraint)||0));
const stDelta = names.map(n => Number((((agents[n]||{{}}).steering_delta||{{}}).delta)||0));
Plotly.newPlot("agent_steer_plot", [
  {{x:names, y:stSignal, type:"bar", name:"signal"}},
  {{x:names, y:stConstraint, type:"bar", name:"constraint"}},
  {{x:names, y:stDelta, type:"bar", name:"delta"}}
], {{title:"Agent Steering Deltas", barmode:"group"}}, {{responsive:true}});

const A = S.synthesized_action || {{}};
const md = A.mix_delta || {{}};
const sd = A.steering_delta || {{}};
Plotly.newPlot("synth_plot", [
  {{x:["mix_priority","mix_novelty","mix_repair"], y:[Number(md.priority||0),Number(md.novelty||0),Number(md.repair||0)], type:"bar", name:"mix_delta"}},
  {{x:["steer_signal","steer_constraint","steer_delta"], y:[Number(sd.signal||0),Number(sd.constraint||0),Number(sd.delta||0)], type:"bar", name:"steering_delta"}},
  {{x:["generation_step","risk_modulation"], y:[Number(A.generation_step||0),Number(A.risk_modulation||0)], type:"bar", name:"other"}}
], {{title:"Synthesized Action"}}, {{responsive:true}});

const H = Array.isArray(S.history_tail) ? S.history_tail : [];
Plotly.newPlot("history_plot", [
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.synthesis_score||0)), type:"scatter", mode:"lines+markers", name:"synthesis_score"}},
  {{x:H.map((_,i)=>i+1), y:H.map(h=>Number(h.conflict_level||0)), type:"scatter", mode:"lines+markers", name:"conflict_level"}}
], {{title:"Multi-Agent Trend"}}, {{responsive:true}});

const CM = S.conflict_matrix || {{}};
const hmNames = Object.keys(CM);
const z = hmNames.map(r => hmNames.map(c => Number(((CM[r]||{{}})[c]) || 0)));
Plotly.newPlot("conflict_heatmap", [{{
  z, x:hmNames, y:hmNames, type:"heatmap", colorscale:"YlOrRd", zmin:0, zmax:1
}}], {{title:"Conflict Matrix"}}, {{responsive:true}});

const reason = Array.isArray(S.reasoning) ? S.reasoning : [];
document.getElementById("reasoning").textContent = JSON.stringify({{
  reasoning: reason,
  suggested_resolution: S.suggested_resolution || ""
}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Multi-Agent dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_multiagent_output.json")
    parser.add_argument("--consensus-json", default="no_stall/research/civilization_multiagent_consensus.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_multiagent_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/civilization_multiagent_dashboard.html")
    parser.add_argument("--output-dashboard-json", default="no_stall/research/civilization_multiagent_dashboard.json")
    args = parser.parse_args()

    out = _read_json(Path(args.output_json))
    consensus = _read_json(Path(args.consensus_json))
    hist = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(out, consensus, hist)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.output_json, args.consensus_json, args.history_jsonl), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_multiagent_dashboard_html={p_html}")
    print(f"civilization_multiagent_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
