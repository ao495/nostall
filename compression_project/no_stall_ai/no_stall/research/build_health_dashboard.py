"""Build Plotly dashboard for NoStall health events."""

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


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def build_payload(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ts = [str(r.get("timestamp", "")) for r in rows]
    status = [str(r.get("status", "unknown")) for r in rows]
    fail_count = [_safe_float((r.get("overall") or {}).get("fail_count"), 0.0) for r in rows]
    lineage_factor = [_safe_float((r.get("metrics") or {}).get("lineage_factor"), 0.0) for r in rows]
    lineage_delta = [_safe_float((r.get("metrics") or {}).get("lineage_delta"), 0.0) for r in rows]
    hyper_count = [_safe_float((r.get("metrics") or {}).get("hyper_count"), 0.0) for r in rows]
    stable_count = [_safe_float((r.get("metrics") or {}).get("stable_count"), 0.0) for r in rows]
    deprecated_count = [_safe_float((r.get("metrics") or {}).get("deprecated_count"), 0.0) for r in rows]
    accepted_recent = [_safe_float((r.get("metrics") or {}).get("accepted_recent"), 0.0) for r in rows]
    rejected_recent = [_safe_float((r.get("metrics") or {}).get("rejected_recent"), 0.0) for r in rows]
    return {
        "count": len(rows),
        "timestamp": ts,
        "status": status,
        "fail_count": fail_count,
        "lineage_factor": lineage_factor,
        "lineage_delta": lineage_delta,
        "hyper_count": hyper_count,
        "stable_count": stable_count,
        "deprecated_count": deprecated_count,
        "accepted_recent": accepted_recent,
        "rejected_recent": rejected_recent,
    }


def render_html(payload: Dict[str, Any], source: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Health Dashboard</title>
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
      <h2>NoStall Health Dashboard</h2>
      <div>source: {source}</div>
      <div>rows: <span id="rows"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="status_plot"></div></div>
      <div class="card"><div id="fail_plot"></div></div>
      <div class="card"><div id="lineage_plot"></div></div>
      <div class="card"><div id="hyper_plot"></div></div>
      <div class="card"><div id="law_plot"></div></div>
      <div class="card"><div id="adopt_plot"></div></div>
    </div>
  </div>
<script>
const D = {data};
document.getElementById("rows").textContent = D.count;
const base = {{ paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:16,t:44,b:48}} }};

const statusCounts = D.status.reduce((acc, x) => {{ acc[x] = (acc[x] || 0) + 1; return acc; }}, {{}});
Plotly.newPlot("status_plot",[
  {{x:Object.keys(statusCounts), y:Object.values(statusCounts), type:"bar", name:"status"}}
],{{...base,title:"health status distribution"}},{{responsive:true}});

Plotly.newPlot("fail_plot",[
  {{x:D.timestamp, y:D.fail_count, mode:"lines+markers", name:"fail_count"}}
],{{...base,title:"line fail count trend"}},{{responsive:true}});

Plotly.newPlot("lineage_plot",[
  {{x:D.timestamp, y:D.lineage_factor, mode:"lines+markers", name:"lineage_factor"}},
  {{x:D.timestamp, y:D.lineage_delta, mode:"lines+markers", name:"lineage_delta"}}
],{{...base,title:"lineage factor trend"}},{{responsive:true}});

Plotly.newPlot("hyper_plot",[
  {{x:D.timestamp, y:D.hyper_count, mode:"lines+markers", name:"hyper_count"}}
],{{...base,title:"hyper count trend"}},{{responsive:true}});

Plotly.newPlot("law_plot",[
  {{x:D.timestamp, y:D.stable_count, mode:"lines+markers", name:"stable_count"}},
  {{x:D.timestamp, y:D.deprecated_count, mode:"lines+markers", name:"deprecated_count"}}
],{{...base,title:"law lifecycle counts"}},{{responsive:true}});

Plotly.newPlot("adopt_plot",[
  {{x:D.timestamp, y:D.accepted_recent, mode:"lines+markers", name:"accepted_recent"}},
  {{x:D.timestamp, y:D.rejected_recent, mode:"lines+markers", name:"rejected_recent"}}
],{{...base,title:"adoption recent trend"}},{{responsive:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build health dashboard from health events.")
    parser.add_argument("--input-jsonl", default="no_stall/research/health_events.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/health_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/health_dashboard_data.json")
    args = parser.parse_args()

    rows = _read_jsonl(Path(args.input_jsonl))
    if not rows:
        raise SystemExit(f"No health rows: {args.input_jsonl}")
    payload = build_payload(rows)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(render_html(payload, args.input_jsonl), encoding="utf-8")
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
