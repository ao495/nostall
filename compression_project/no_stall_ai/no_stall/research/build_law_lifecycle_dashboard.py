"""Build dashboard for law lifecycle states, maturity, and retire events."""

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


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_counts(rules: List[Dict[str, Any]]) -> Dict[str, int]:
    counts = {"candidate": 0, "active": 0, "stable": 0, "deprecated": 0}
    for payload in rules:
        lifecycle = payload.get("lifecycle", {}) if isinstance(payload.get("lifecycle"), dict) else {}
        state = str(lifecycle.get("state", "candidate"))
        counts[state] = counts.get(state, 0) + 1
    return counts


def build_payload(
    rule_files: List[Path],
    lifecycle_rows: List[Dict[str, Any]],
    retire_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    rules = [_read_json(path) for path in rule_files if path.exists()]
    state_counts = _to_counts([r for r in rules if isinstance(r, dict)])
    ts = [str(r.get("generated_utc") or r.get("timestamp") or "") for r in lifecycle_rows]
    maturity_scores = [
        _safe_float(r.get("maturity", {}).get("maturity_score"), 0.0)
        if isinstance(r.get("maturity"), dict)
        else 0.0
        for r in lifecycle_rows
    ]
    regression_rates = [
        _safe_float(r.get("maturity", {}).get("regression_rate"), 0.0)
        if isinstance(r.get("maturity"), dict)
        else 0.0
        for r in lifecycle_rows
    ]
    adoption_count = [
        _safe_float(r.get("maturity", {}).get("adoption_count"), 0.0)
        if isinstance(r.get("maturity"), dict)
        else 0.0
        for r in lifecycle_rows
    ]

    retire_ts = [str(r.get("timestamp", "")) for r in retire_rows]
    retire_files = [str(r.get("law_file", "")) for r in retire_rows]
    retired_causal = [_safe_float(r.get("retired_causal_rules"), 0.0) for r in retire_rows]

    return {
        "rule_files": [str(p) for p in rule_files],
        "state_counts": state_counts,
        "lifecycle_count": len(lifecycle_rows),
        "retire_event_count": len(retire_rows),
        "timestamp": ts,
        "maturity_score": maturity_scores,
        "regression_rate": regression_rates,
        "adoption_count": adoption_count,
        "retire_timestamp": retire_ts,
        "retire_law_file": retire_files,
        "retired_causal_rules": retired_causal,
    }


def render_html(payload: Dict[str, Any], lifecycle_source: str, retire_source: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Law Lifecycle Dashboard</title>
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
      <h2>NoStall Law Lifecycle Dashboard</h2>
      <div>lifecycle source: {lifecycle_source}</div>
      <div>retire source: {retire_source}</div>
      <div>rules tracked: <span id="rule_count"></span></div>
      <div>retire events: <span id="retire_count"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="state_plot"></div></div>
      <div class="card"><div id="maturity_plot"></div></div>
      <div class="card"><div id="reg_plot"></div></div>
      <div class="card"><div id="adoption_plot"></div></div>
      <div class="card"><div id="retire_plot"></div></div>
      <div class="card"><div id="retire_causal_plot"></div></div>
    </div>
  </div>
<script>
const D = {data};
document.getElementById("rule_count").textContent = D.rule_files.length;
document.getElementById("retire_count").textContent = D.retire_event_count;
const base = {{ paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:16,t:44,b:48}} }};
Plotly.newPlot("state_plot",[
  {{x:Object.keys(D.state_counts), y:Object.values(D.state_counts), type:"bar", name:"state"}}
],{{...base,title:"law state counts"}},{{responsive:true}});
Plotly.newPlot("maturity_plot",[
  {{x:D.timestamp, y:D.maturity_score, mode:"lines+markers", name:"maturity_score"}}
],{{...base,title:"maturity score trend"}},{{responsive:true}});
Plotly.newPlot("reg_plot",[
  {{x:D.timestamp, y:D.regression_rate, mode:"lines+markers", name:"regression_rate"}}
],{{...base,title:"regression rate trend"}},{{responsive:true}});
Plotly.newPlot("adoption_plot",[
  {{x:D.timestamp, y:D.adoption_count, mode:"lines+markers", name:"adoption_count"}}
],{{...base,title:"adoption count trend"}},{{responsive:true}});
const retireCountByTime = D.retire_timestamp.reduce((acc, x) => {{ acc[x] = (acc[x] || 0) + 1; return acc; }}, {{}});
Plotly.newPlot("retire_plot",[
  {{x:Object.keys(retireCountByTime), y:Object.values(retireCountByTime), type:"bar", name:"retire_events"}}
],{{...base,title:"retire events timeline"}},{{responsive:true}});
Plotly.newPlot("retire_causal_plot",[
  {{x:D.retire_timestamp, y:D.retired_causal_rules, mode:"lines+markers", name:"retired_causal_rules"}}
],{{...base,title:"retired causal rules"}},{{responsive:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build law lifecycle dashboard.")
    parser.add_argument(
        "--rule-files",
        nargs="+",
        default=[
            "no_stall/ab_test/law_candidate.json",
            "no_stall/ab_test/law_candidate.next.json",
            "no_stall/ab_test/law.json",
        ],
    )
    parser.add_argument(
        "--lifecycle-report",
        default="no_stall/research/law_lifecycle_report.jsonl",
    )
    parser.add_argument(
        "--retire-report",
        default="no_stall/research/law_retire_report.jsonl",
    )
    parser.add_argument(
        "--output-html",
        default="no_stall/research/law_lifecycle_dashboard.html",
    )
    parser.add_argument(
        "--output-json",
        default="no_stall/research/law_lifecycle_data.json",
    )
    args = parser.parse_args()

    rule_paths = [Path(p) for p in args.rule_files]
    lifecycle_rows = _read_jsonl(Path(args.lifecycle_report))
    retire_rows = _read_jsonl(Path(args.retire_report))
    payload = build_payload(rule_paths, lifecycle_rows, retire_rows)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)

    out_html.write_text(
        render_html(payload, args.lifecycle_report, args.retire_report),
        encoding="utf-8",
    )
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
