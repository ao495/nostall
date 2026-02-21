"""Build anomaly+drift dashboard for NoStall."""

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


def build_payload(anomaly_report: Dict[str, Any], drift_report: Dict[str, Any], anomaly_events: List[Dict[str, Any]]) -> Dict[str, Any]:
    ts = [str(r.get("timestamp", "")) for r in anomaly_events]
    score = [_safe_float(r.get("anomaly_score"), 0.0) for r in anomaly_events]
    risk = [str(r.get("risk_level", "green")) for r in anomaly_events]
    z_fail = [_safe_float((r.get("signals") or {}).get("zscore", {}).get("fail"), 0.0) for r in anomaly_events]
    z_reject = [_safe_float((r.get("signals") or {}).get("zscore", {}).get("rejected_recent"), 0.0) for r in anomaly_events]
    z_hyper = [_safe_float((r.get("signals") or {}).get("zscore", {}).get("hyper_delta"), 0.0) for r in anomaly_events]
    z_lineage = [_safe_float((r.get("signals") or {}).get("zscore", {}).get("lineage_delta"), 0.0) for r in anomaly_events]
    return {
        "latest_anomaly": anomaly_report,
        "latest_drift": drift_report,
        "history": {
            "timestamp": ts,
            "anomaly_score": score,
            "risk_level": risk,
            "z_fail": z_fail,
            "z_reject": z_reject,
            "z_hyper": z_hyper,
            "z_lineage": z_lineage,
        },
    }


def render_html(payload: Dict[str, Any], anomaly_path: str, drift_path: str, events_path: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Anomaly/Drift Dashboard</title>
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
      <h2>NoStall Anomaly/Drift Dashboard</h2>
      <div>anomaly source: {anomaly_path}</div>
      <div>drift source: {drift_path}</div>
      <div>events source: {events_path}</div>
      <div>risk level: <b id="risk"></b></div>
      <div>risk score: <b id="risk_score"></b></div>
    </div>
    <div class="grid">
      <div class="card"><div id="risk_plot"></div></div>
      <div class="card"><div id="z_plot"></div></div>
      <div class="card"><div id="forecast_plot"></div></div>
      <div class="card"><div id="recommend_plot"></div></div>
    </div>
  </div>
<script>
const D = {data};
const H = D.history;
document.getElementById("risk").textContent = (D.latest_drift.risk_level || "unknown");
document.getElementById("risk_score").textContent = (D.latest_drift.risk_score ?? 0).toFixed(4);
const base = {{ paper_bgcolor:"rgba(0,0,0,0)", plot_bgcolor:"rgba(0,0,0,0)", margin:{{l:50,r:16,t:44,b:48}} }};

Plotly.newPlot("risk_plot",[
  {{x:H.timestamp, y:H.anomaly_score, mode:"lines+markers", name:"anomaly_score"}}
],{{...base,title:"Anomaly Score Trend"}},{{responsive:true}});

Plotly.newPlot("z_plot",[
  {{x:H.timestamp, y:H.z_fail, mode:"lines+markers", name:"z_fail"}},
  {{x:H.timestamp, y:H.z_reject, mode:"lines+markers", name:"z_reject"}},
  {{x:H.timestamp, y:H.z_hyper, mode:"lines+markers", name:"z_hyper"}},
  {{x:H.timestamp, y:H.z_lineage, mode:"lines+markers", name:"z_lineage"}}
],{{...base,title:"Signal Z-Score Trend"}},{{responsive:true}});

const F = D.latest_drift.forecast || {{}};
const S = D.latest_drift.series_latest || {{}};
Plotly.newPlot("forecast_plot",[
  {{x:["lineage_factor","hyper_count","rejected_recent","fail_count"], y:[S.lineage_factor||0,S.hyper_count||0,S.rejected_recent||0,S.fail_count||0], type:"bar", name:"current"}},
  {{x:["lineage_factor","hyper_count","rejected_recent","fail_count"], y:[F.lineage_factor_next||0,F.hyper_count_next||0,F.rejected_recent_next||0,F.fail_count_next||0], type:"bar", name:"forecast"}}
],{{...base,title:"Current vs Forecast"}},{{responsive:true}});

const rec = D.latest_drift.recommendation || [];
Plotly.newPlot("recommend_plot",[
  {{x:rec.map((_,i)=>`rec_${{i+1}}`), y:rec.map(_=>1), type:"bar", text:rec, textposition:"auto", name:"recommendation"}}
],{{...base,title:"Recommendations"}},{{responsive:true}});
</script></body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build anomaly/drift dashboard.")
    parser.add_argument("--anomaly-report", default="no_stall/research/anomaly_report.json")
    parser.add_argument("--drift-forecast", default="no_stall/research/drift_forecast.json")
    parser.add_argument("--anomaly-events", default="no_stall/research/anomaly_events.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/anomaly_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/anomaly_dashboard_data.json")
    args = parser.parse_args()

    anomaly_report = _read_json(Path(args.anomaly_report))
    drift_report = _read_json(Path(args.drift_forecast))
    anomaly_events = _read_jsonl(Path(args.anomaly_events))
    payload = build_payload(anomaly_report, drift_report, anomaly_events)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(
        render_html(payload, args.anomaly_report, args.drift_forecast, args.anomaly_events),
        encoding="utf-8",
    )
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
