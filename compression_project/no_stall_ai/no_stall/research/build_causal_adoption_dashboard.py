"""Build causal adoption dashboard from adoption report JSONL."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _f(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_payload(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ts = [str(r.get("timestamp") or r.get("generated_utc") or "") for r in rows]
    accepted = [1 if bool(r.get("accepted", False)) else 0 for r in rows]
    score = [_f(r.get("score", r.get("improvement_score")), 0.0) for r in rows]
    causal_effect = [_f(r.get("causal_effect_score"), 0.0) for r in rows]
    rollback_old = [_f(r.get("rollback_old"), 0.0) for r in rows]
    rollback_new = [_f(r.get("rollback_new"), 0.0) for r in rows]
    cost_old = [_f(r.get("cost_old"), 0.0) for r in rows]
    cost_new = [_f(r.get("cost_new"), 0.0) for r in rows]
    event_type = [str(r.get("event", "auto_accept")) for r in rows]
    return {
        "count": len(rows),
        "timestamp": ts,
        "accepted": accepted,
        "score": score,
        "causal_effect_score": causal_effect,
        "rollback_old": rollback_old,
        "rollback_new": rollback_new,
        "cost_old": cost_old,
        "cost_new": cost_new,
        "event_type": event_type,
    }


def render_html(payload: Dict[str, Any], source: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Causal Adoption Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family: "Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #ddd; border-radius:10px; margin-bottom:12px; padding:8px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:980px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Causal Adoption Dashboard</h2>
      <div>source: {source}</div>
      <div>rows: <span id="rows"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="adopt_plot"></div></div>
      <div class="card"><div id="causal_plot"></div></div>
      <div class="card"><div id="rollback_plot"></div></div>
      <div class="card"><div id="cost_plot"></div></div>
      <div class="card"><div id="event_plot"></div></div>
    </div>
  </div>
<script>
const D = {data};
document.getElementById("rows").textContent = D.count;
const base = {{ paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:16,t:44,b:48}} }};
Plotly.newPlot("adopt_plot",[{{x:D.timestamp,y:D.accepted,type:"bar",name:"accepted"}}],{{...base,title:"causal adoption timeline"}},{{responsive:true}});
Plotly.newPlot("causal_plot",[{{x:D.timestamp,y:D.causal_effect_score,mode:"lines+markers",name:"causal_effect"}}],{{...base,title:"causal effect score"}},{{responsive:true}});
Plotly.newPlot("rollback_plot",[
  {{x:D.timestamp,y:D.rollback_old,mode:"lines+markers",name:"rollback_old"}},
  {{x:D.timestamp,y:D.rollback_new,mode:"lines+markers",name:"rollback_new"}}
],{{...base,title:"rollback old/new"}},{{responsive:true}});
Plotly.newPlot("cost_plot",[
  {{x:D.timestamp,y:D.cost_old,mode:"lines+markers",name:"cost_old"}},
  {{x:D.timestamp,y:D.cost_new,mode:"lines+markers",name:"cost_new"}}
],{{...base,title:"cost reduction old/new"}},{{responsive:true}});
const eventCounts = D.event_type.reduce((acc, x) => {{ acc[x] = (acc[x] || 0) + 1; return acc; }}, {{}});
Plotly.newPlot("event_plot",[{{x:Object.keys(eventCounts),y:Object.values(eventCounts),type:"bar",name:"events"}}],{{...base,title:"event breakdown"}},{{responsive:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build causal adoption dashboard.")
    parser.add_argument("--input-jsonl", default="no_stall/research/causal_adoption_report.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/causal_adoption_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/causal_adoption_data.json")
    args = parser.parse_args()

    rows = _read_jsonl(Path(args.input_jsonl))
    if not rows:
        raise SystemExit(f"No adoption rows: {args.input_jsonl}")
    payload = build_payload(rows)
    html = render_html(payload, args.input_jsonl)
    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
