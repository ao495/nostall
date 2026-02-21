"""Build dashboard for self-stabilizer outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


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


def build_payload(latest: Dict[str, Any], events: List[Dict[str, Any]]) -> Dict[str, Any]:
    ts = [str(r.get("timestamp", "")) for r in events]
    bucket = [str((r.get("risk") or {}).get("bucket", "low")) for r in events]
    lineage_before = [_safe_float((r.get("before") or {}).get("lineage_factor"), 0.0) for r in events]
    lineage_after = [_safe_float((r.get("after") or {}).get("lineage_factor"), 0.0) for r in events]
    mutation_before = [_safe_float((r.get("before") or {}).get("mutation_rate"), 0.0) for r in events]
    mutation_after = [_safe_float((r.get("after") or {}).get("mutation_rate"), 0.0) for r in events]
    selection_before = [_safe_float((r.get("before") or {}).get("selection_pressure"), 0.0) for r in events]
    selection_after = [_safe_float((r.get("after") or {}).get("selection_pressure"), 0.0) for r in events]
    pop_before = [_safe_float((r.get("before") or {}).get("population_cap_step"), 0.0) for r in events]
    pop_after = [_safe_float((r.get("after") or {}).get("population_cap_step"), 0.0) for r in events]

    bucket_counts: Dict[str, int] = {"low": 0, "mid": 0, "high": 0}
    for b in bucket:
        k = b if b in bucket_counts else "low"
        bucket_counts[k] += 1

    return {
        "latest": latest,
        "count": len(events),
        "history": {
            "timestamp": ts,
            "bucket": bucket,
            "lineage_before": lineage_before,
            "lineage_after": lineage_after,
            "mutation_before": mutation_before,
            "mutation_after": mutation_after,
            "selection_before": selection_before,
            "selection_after": selection_after,
            "population_before": pop_before,
            "population_after": pop_after,
        },
        "bucket_counts": bucket_counts,
    }


def render_html(payload: Dict[str, Any], actions_path: str, events_path: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Stabilizer Dashboard</title>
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
      <h2>NoStall Stabilizer Dashboard</h2>
      <div>actions source: {actions_path}</div>
      <div>events source: {events_path}</div>
      <div>events rows: <b id="rows"></b></div>
      <div>latest bucket: <b id="bucket"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="bucket_plot"></div></div>
      <div class="card"><div id="lineage_plot"></div></div>
      <div class="card"><div id="mutation_plot"></div></div>
      <div class="card"><div id="selection_plot"></div></div>
      <div class="card"><div id="population_plot"></div></div>
      <div class="card"><div id="delta_plot"></div></div>
    </div>
  </div>
<script>
const D = {data};
const H = D.history;
const L = D.latest || {{}};
document.getElementById("rows").textContent = D.count;
document.getElementById("bucket").textContent = ((L.risk || {{}}).bucket || "low");
const base = {{ paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:16,t:44,b:48}} }};

Plotly.newPlot("bucket_plot",[
  {{x:Object.keys(D.bucket_counts), y:Object.values(D.bucket_counts), type:"bar", name:"risk_bucket"}}
],{{...base,title:"Risk Bucket Distribution"}},{{responsive:true}});

Plotly.newPlot("lineage_plot",[
  {{x:H.timestamp, y:H.lineage_before, mode:"lines+markers", name:"lineage_before"}},
  {{x:H.timestamp, y:H.lineage_after, mode:"lines+markers", name:"lineage_after"}}
],{{...base,title:"Lineage Factor Before/After"}},{{responsive:true}});

Plotly.newPlot("mutation_plot",[
  {{x:H.timestamp, y:H.mutation_before, mode:"lines+markers", name:"mutation_before"}},
  {{x:H.timestamp, y:H.mutation_after, mode:"lines+markers", name:"mutation_after"}}
],{{...base,title:"Mutation Rate Before/After"}},{{responsive:true}});

Plotly.newPlot("selection_plot",[
  {{x:H.timestamp, y:H.selection_before, mode:"lines+markers", name:"selection_before"}},
  {{x:H.timestamp, y:H.selection_after, mode:"lines+markers", name:"selection_after"}}
],{{...base,title:"Selection Pressure Before/After"}},{{responsive:true}});

Plotly.newPlot("population_plot",[
  {{x:H.timestamp, y:H.population_before, mode:"lines+markers", name:"population_before"}},
  {{x:H.timestamp, y:H.population_after, mode:"lines+markers", name:"population_after"}}
],{{...base,title:"Population Cap Step Before/After"}},{{responsive:true}});

const deltaLineage = H.lineage_after.map((v, i) => v - H.lineage_before[i]);
const deltaMutation = H.mutation_after.map((v, i) => v - H.mutation_before[i]);
const deltaSelection = H.selection_after.map((v, i) => v - H.selection_before[i]);
const deltaPopulation = H.population_after.map((v, i) => v - H.population_before[i]);
Plotly.newPlot("delta_plot",[
  {{x:H.timestamp, y:deltaLineage, mode:"lines+markers", name:"delta_lineage"}},
  {{x:H.timestamp, y:deltaMutation, mode:"lines+markers", name:"delta_mutation"}},
  {{x:H.timestamp, y:deltaSelection, mode:"lines+markers", name:"delta_selection"}},
  {{x:H.timestamp, y:deltaPopulation, mode:"lines+markers", name:"delta_population"}}
],{{...base,title:"Parameter Delta Trend"}},{{responsive:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build stabilizer dashboard.")
    parser.add_argument("--actions-json", default="no_stall/research/stabilizer_actions.json")
    parser.add_argument("--events-jsonl", default="no_stall/research/stabilizer_events.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/stabilizer_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/stabilizer_dashboard_data.json")
    args = parser.parse_args()

    latest = _read_json(Path(args.actions_json))
    events = _read_jsonl(Path(args.events_jsonl))
    if not latest and not events:
        raise SystemExit("No stabilizer inputs found.")
    payload = build_payload(latest, events)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(
        render_html(payload, args.actions_json, args.events_jsonl),
        encoding="utf-8",
    )
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
