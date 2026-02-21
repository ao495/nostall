"""Build dashboard for Civilization Meta-Causality (37th line)."""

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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_payload(data: Dict[str, Any], summary: Dict[str, Any]) -> Dict[str, Any]:
    nodes = data.get("nodes", []) if isinstance(data.get("nodes"), list) else []
    edges = data.get("edges", []) if isinstance(data.get("edges"), list) else []
    top_rules = summary.get("top_causal_rules", []) if isinstance(summary.get("top_causal_rules"), list) else []
    return {
        "timestamp": str(data.get("timestamp", "")),
        "dominant_factor": str(summary.get("dominant_factor", data.get("dominant_factor", ""))),
        "causal_priority": summary.get("causal_priority", data.get("causal_priority", [])),
        "edge_count": int(_safe_float(summary.get("edge_count"), len(edges))),
        "node_count": int(_safe_float(summary.get("node_count"), len(nodes))),
        "top_rules": top_rules,
        "recommended_policy_adjustment": summary.get(
            "recommended_policy_adjustment",
            data.get("recommended_policy_adjustment", {}),
        ),
        "nodes": nodes,
        "edges": edges[:80],  # UI負荷を抑える
        "context": data.get("context", {}) if isinstance(data.get("context"), dict) else {},
    }


def _sankey_indices(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    ids = [str(n.get("id", "")) for n in nodes]
    idx = {n: i for i, n in enumerate(ids)}
    src = []
    dst = []
    val = []
    txt = []
    for e in edges:
        s = str(e.get("source", ""))
        t = str(e.get("target", ""))
        if s not in idx or t not in idx:
            continue
        src.append(idx[s])
        dst.append(idx[t])
        w = _safe_float(e.get("causality"), 0.0)
        val.append(max(0.001, w))
        txt.append(f"{s} -> {t} ({w:.3f})")
    return {"labels": ids, "source": src, "target": dst, "value": val, "text": txt}


def render_html(payload: Dict[str, Any], src_data: str, src_summary: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Meta-Causality</title>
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
      <h2>Civilization Meta-Causality</h2>
      <div>source: <code>{src_data}</code> / <code>{src_summary}</code></div>
      <div>dominant_factor: <b id="dominant"></b> | nodes: <b id="nodes"></b> | edges: <b id="edges"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="sankey"></div></div>
      <div class="card"><div id="top_pairs"></div></div>
      <div class="card">
        <h3>Causal Priority</h3>
        <ul id="priority"></ul>
      </div>
      <div class="card">
        <h3>Recommended Policy Adjustment</h3>
        <pre id="adjustment"></pre>
      </div>
    </div>
  </div>
<script>
const S = {data};
document.getElementById("dominant").textContent = S.dominant_factor || "";
document.getElementById("nodes").textContent = String(S.node_count || 0);
document.getElementById("edges").textContent = String(S.edge_count || 0);

const ids = (S.nodes || []).map(n => String(n.id || ""));
const idx = Object.fromEntries(ids.map((v, i) => [v, i]));
const source = [];
const target = [];
const value = [];
const text = [];
for (const e of (S.edges || [])) {{
  const s = String(e.source || "");
  const t = String(e.target || "");
  if (!(s in idx) || !(t in idx)) continue;
  source.push(idx[s]);
  target.push(idx[t]);
  const w = Number(e.causality || 0);
  value.push(Math.max(0.001, w));
  text.push(`${{s}} -> ${{t}} (${{w.toFixed(3)}})`);
}}
Plotly.newPlot("sankey", [{{
  type: "sankey",
  arrangement: "snap",
  node: {{ label: ids, pad: 12, thickness: 12, color: "#4f46e5" }},
  link: {{ source, target, value, label: text }}
}}], {{ title: "Causal Graph (Sankey)" }}, {{responsive:true}});

const top = Array.isArray(S.top_rules) ? S.top_rules.slice(0, 5) : [];
Plotly.newPlot("top_pairs", [{{
  x: top.map(x => String(x.rule || "")),
  y: top.map(x => Number(x.causality || 0)),
  type: "bar",
  marker: {{color: "#0ea5e9"}},
  text: top.map(x => `conf=${{Number(x.confidence || 0).toFixed(2)}}`),
  textposition: "auto"
}}], {{ title: "Top Causal Pairs", yaxis: {{range:[0,1]}} }}, {{responsive:true}});

for (const p of (Array.isArray(S.causal_priority) ? S.causal_priority : [])) {{
  const li = document.createElement("li");
  li.textContent = p;
  document.getElementById("priority").appendChild(li);
}}
document.getElementById("adjustment").textContent = JSON.stringify(S.recommended_policy_adjustment || {{}}, null, 2);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Meta-Causality dashboard.")
    parser.add_argument("--output-json", default="no_stall/research/civilization_meta_causality.json")
    parser.add_argument("--summary-json", default="no_stall/research/civilization_meta_causality_summary.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_meta_causality_dashboard.html")
    parser.add_argument(
        "--output-dashboard-json",
        default="no_stall/research/civilization_meta_causality_dashboard.json",
    )
    args = parser.parse_args()

    data = _read_json(Path(args.output_json))
    summary = _read_json(Path(args.summary_json))
    payload = build_payload(data, summary)

    p_html = Path(args.output_html)
    p_json = Path(args.output_dashboard_json)
    p_html.parent.mkdir(parents=True, exist_ok=True)
    p_json.parent.mkdir(parents=True, exist_ok=True)
    p_html.write_text(render_html(payload, args.output_json, args.summary_json), encoding="utf-8")
    p_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"civilization_meta_causality_dashboard_html={p_html}")
    print(f"civilization_meta_causality_dashboard_json={p_json}")


if __name__ == "__main__":
    main()
