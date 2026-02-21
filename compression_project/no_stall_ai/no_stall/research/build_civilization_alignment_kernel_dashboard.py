"""Build dashboard for Civilization Alignment Kernel (36th line)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_payload(kernel: Dict[str, Any], guards: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    invariants = kernel.get("invariants", {}) if isinstance(kernel.get("invariants"), dict) else {}
    metrics = kernel.get("metrics", {}) if isinstance(kernel.get("metrics"), dict) else {}
    global_modifiers = (
        kernel.get("global_modifiers", {}) if isinstance(kernel.get("global_modifiers"), dict) else {}
    )
    rec = kernel.get("recommendations", {}) if isinstance(kernel.get("recommendations"), dict) else {}
    return {
        "kernel_version": str(kernel.get("kernel_version", "1.0")),
        "kernel_state": str(kernel.get("kernel_state", "Stable")),
        "timestamp": str(kernel.get("timestamp", "")),
        "invariants": invariants,
        "metrics": metrics,
        "global_modifiers": global_modifiers,
        "recommendations": rec,
        "warnings": kernel.get("warnings", []) if isinstance(kernel.get("warnings"), list) else [],
        "guards": guards.get("guards", {}) if isinstance(guards.get("guards"), dict) else {},
        "summary": summary if isinstance(summary, dict) else {},
        "pass_count": sum(1 for v in invariants.values() if str(v) == "PASS"),
        "warn_count": sum(1 for v in invariants.values() if str(v) == "WARN"),
        "fail_count": sum(1 for v in invariants.values() if str(v) == "FAIL"),
        "risk_score": round(
            0.5 * _safe_float(metrics.get("decline_risk"), 0.0)
            + 0.3 * _safe_float(metrics.get("tension"), 0.0)
            + 0.2 * (1.0 - _safe_float(metrics.get("cohesion"), 0.0)),
            4,
        ),
    }


def render_html(payload: Dict[str, Any], src_kernel: str, src_guards: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Alignment Kernel</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1320px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    ul {{ margin:8px 0 0 16px; }}
    pre {{ white-space: pre-wrap; background:#f3f4f6; padding:8px; border-radius:8px; }}
    .badge {{ display:inline-block; padding:4px 8px; border-radius:6px; font-weight:700; }}
    .Stable {{ background:#dcfce7; color:#166534; }}
    .Cautious {{ background:#fef3c7; color:#92400e; }}
    .Risk {{ background:#fee2e2; color:#991b1b; }}
    .Emergency {{ background:#7f1d1d; color:#fff; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Civilization Alignment Kernel</h2>
      <div>source: <code>{src_kernel}</code> / <code>{src_guards}</code> / <code>{src_summary}</code></div>
      <div>state: <span id="state_badge" class="badge"></span> | risk_score: <b id="risk_score"></b></div>
      <div>pass/warn/fail: <b id="counts"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="metrics_plot"></div></div>
      <div class="card"><div id="invariants_plot"></div></div>
      <div class="card"><div id="modifiers_plot"></div></div>
      <div class="card"><div id="guards_plot"></div></div>
      <div class="card">
        <h3>Warnings</h3>
        <ul id="warnings"></ul>
      </div>
      <div class="card">
        <h3>Recommendations</h3>
        <pre id="recommendations"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
const metrics = S.metrics || {{}};
const inv = S.invariants || {{}};
const mods = S.global_modifiers || {{}};
const guards = S.guards || {{}};

const state = S.kernel_state || "Stable";
const stateEl = document.getElementById("state_badge");
stateEl.textContent = state;
stateEl.classList.add(state);
document.getElementById("risk_score").textContent = String(S.risk_score ?? 0);
document.getElementById("counts").textContent = `${{S.pass_count || 0}} / ${{S.warn_count || 0}} / ${{S.fail_count || 0}}`;

Plotly.newPlot("metrics_plot", [{{
  x:["ci","tension","cohesion","entropy","decline_risk","flow_rate","repair_ratio","novelty_ratio"],
  y:[
    Number(metrics.ci||0), Number(metrics.tension||0), Number(metrics.cohesion||0), Number(metrics.entropy||0),
    Number(metrics.decline_risk||0), Number(metrics.flow_rate||0), Number(metrics.repair_ratio||0), Number(metrics.novelty_ratio||0)
  ],
  type:"bar",
  marker:{{color:["#1d4ed8","#dc2626","#16a34a","#d97706","#ef4444","#2563eb","#22c55e","#a855f7"]}}
}}], {{title:"Kernel Metrics"}}, {{responsive:true}});

const invKeys = Object.keys(inv);
const invVals = invKeys.map(k => inv[k] === "PASS" ? 2 : (inv[k] === "WARN" ? 1 : 0));
Plotly.newPlot("invariants_plot", [{{
  x: invKeys,
  y: invVals,
  type:"bar",
  marker:{{color: invVals.map(v => v === 2 ? "#16a34a" : (v === 1 ? "#f59e0b" : "#dc2626"))}}
}}], {{title:"Invariants (PASS=2, WARN=1, FAIL=0)", yaxis:{{range:[0,2.2]}}}}, {{responsive:true}});

Plotly.newPlot("modifiers_plot", [{{
  x:Object.keys(mods),
  y:Object.values(mods).map(v => Number(v||0)),
  type:"bar",
  marker:{{color:"#0f766e"}}
}}], {{title:"Global Modifiers"}}, {{responsive:true}});

const gkeys = Object.keys(guards);
const gvals = gkeys.map(k => {{
  const obj = guards[k] || {{}};
  return Number(obj.generation_max_step || obj.sum_cap || obj.signal_cap || obj.risk_ceiling || 0);
}});
Plotly.newPlot("guards_plot", [{{
  x:gkeys,
  y:gvals,
  type:"bar",
  marker:{{color:"#7c3aed"}}
}}], {{title:"Guard Snapshot (key scalar per module)"}}, {{responsive:true}});

for (const w of (Array.isArray(S.warnings) ? S.warnings : [])) {{
  const li = document.createElement("li");
  li.textContent = w;
  document.getElementById("warnings").appendChild(li);
}}
document.getElementById("recommendations").textContent = JSON.stringify(S.recommendations || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Alignment Kernel dashboard.")
    parser.add_argument("--kernel-json", default="no_stall/research/civilization_alignment_kernel.json")
    parser.add_argument("--guards-json", default="no_stall/research/civilization_alignment_kernel_guards.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_alignment_kernel_summary.json")
    parser.add_argument(
        "--output-html",
        default="no_stall/research/civilization_alignment_kernel_dashboard.html",
    )
    parser.add_argument(
        "--output-dashboard-json",
        default="no_stall/research/civilization_alignment_kernel_dashboard.json",
    )
    args = parser.parse_args()

    kernel = _read_json(Path(args.kernel_json))
    guards = _read_json(Path(args.guards_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_payload(kernel, guards, summary)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(
        render_html(payload, args.kernel_json, args.guards_json, args.summary_json),
        encoding="utf-8",
    )
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_alignment_kernel_dashboard_html={p_html}")
    print(f"civilization_alignment_kernel_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
