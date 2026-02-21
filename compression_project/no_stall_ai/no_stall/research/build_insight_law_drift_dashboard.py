"""Build dashboard for insight law drift monitor."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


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
                payload = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                rows.append(payload)
    return rows


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def build_payload(summary: Dict[str, Any], history_rows: List[Dict[str, Any]], retired_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    laws = summary.get("laws", {}) if isinstance(summary.get("laws"), dict) else {}
    top = sorted(
        laws.values(),
        key=lambda x: (_safe_float(x.get("current_adoption_rate"), 0.0), _safe_float(x.get("peak_strength"), 0.0)),
        reverse=True,
    )[:5]
    top_ids = [str(x.get("law_id", "")) for x in top if x.get("law_id")]

    history_by_law: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in history_rows:
        law_id = str(row.get("law_id", "")).strip()
        if law_id in top_ids:
            history_by_law[law_id].append(row)
    for law_id in list(history_by_law.keys()):
        history_by_law[law_id] = sorted(history_by_law[law_id], key=lambda x: str(x.get("timestamp", "")))

    series = []
    for law_id in top_ids:
        rows = history_by_law.get(law_id, [])
        series.append(
            {
                "law_id": law_id,
                "timestamp": [str(x.get("timestamp", "")) for x in rows],
                "adoption_rate": [_safe_float(x.get("adoption_rate"), 0.0) for x in rows],
                "strength": [_safe_float(x.get("strength"), 0.0) for x in rows],
                "status": [str(x.get("status", "")) for x in rows],
            }
        )

    growing_rows = sorted(
        [x for x in laws.values() if str(x.get("current_status", "")) == "GROWING"],
        key=lambda x: (_safe_float(x.get("current_adoption_rate"), 0.0), _safe_float(x.get("peak_strength"), 0.0)),
        reverse=True,
    )[:50]
    retired_latest = sorted(
        retired_rows,
        key=lambda x: str(x.get("timestamp", "")),
        reverse=True,
    )[:50]

    return {
        "summary": summary,
        "top_laws": top,
        "top_series": series,
        "growing": growing_rows,
        "retired": retired_latest,
        "history_count": len(history_rows),
        "retired_event_count": len(retired_rows),
    }


def render_html(payload: Dict[str, Any], summary_src: str, history_src: str, retired_src: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Insight Law Drift Monitor</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f8f8fb; color:#1f2937; }}
    .wrap {{ max-width:1280px; margin:20px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dde6; border-radius:10px; padding:10px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:12px; }}
    @media (min-width:960px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    table {{ width:100%; border-collapse:collapse; }}
    th, td {{ border:1px solid #e5e7eb; padding:6px 8px; font-size:12px; text-align:left; }}
    th {{ background:#f3f4f6; }}
    .mono {{ font-family:Consolas, monospace; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>Insight Law Drift Monitor</h2>
      <div>summary: <span class="mono">{summary_src}</span></div>
      <div>history: <span class="mono">{history_src}</span> / rows=<span id="history_count"></span></div>
      <div>retired: <span class="mono">{retired_src}</span> / events=<span id="retired_count"></span></div>
      <div>status_counts: <span id="status_counts"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="adoption_plot"></div></div>
      <div class="card"><div id="strength_plot"></div></div>
      <div class="card"><h3>GROWING Laws</h3><div id="growing_table"></div></div>
      <div class="card"><h3>RETIRED Laws</h3><div id="retired_table"></div></div>
    </div>
  </div>
<script>
const D = {data};
document.getElementById("history_count").textContent = D.history_count ?? 0;
document.getElementById("retired_count").textContent = D.retired_event_count ?? 0;
document.getElementById("status_counts").textContent = JSON.stringify((D.summary || {{}}).status_counts || {{}});
const plotBase = {{
  paper_bgcolor:"rgba(0,0,0,0)",
  plot_bgcolor:"rgba(0,0,0,0)",
  margin:{{l:56,r:14,t:44,b:48}}
}};
const adoptionTraces = (D.top_series || []).map(s => ({{
  x: s.timestamp || [],
  y: s.adoption_rate || [],
  mode: "lines+markers",
  name: s.law_id
}}));
Plotly.newPlot("adoption_plot", adoptionTraces, {{...plotBase, title:"Top5 Adoption Rate Trend", yaxis:{{range:[0,1]}}}}, {{responsive:true}});
const strengthTraces = (D.top_series || []).map(s => ({{
  x: s.timestamp || [],
  y: s.strength || [],
  mode: "lines+markers",
  name: s.law_id
}}));
Plotly.newPlot("strength_plot", strengthTraces, {{...plotBase, title:"Top5 Strength Trend", yaxis:{{range:[0,1]}}}}, {{responsive:true}});

function toTable(rows, columns) {{
  if (!rows || rows.length === 0) return "<div>no rows</div>";
  const head = "<thead><tr>" + columns.map(c => `<th>${{c}}</th>`).join("") + "</tr></thead>";
  const body = "<tbody>" + rows.map(r => "<tr>" + columns.map(c => `<td>${{r[c] ?? ''}}</td>`).join("") + "</tr>").join("") + "</tbody>";
  return `<table>${{head}}${{body}}</table>`;
}}

document.getElementById("growing_table").innerHTML = toTable(
  (D.growing || []).map(x => ({{
    law_id: x.law_id,
    status: x.current_status,
    adoption_rate: Number(x.current_adoption_rate || 0).toFixed(3),
    strength: Number(x.current_strength || 0).toFixed(3),
    alive_days: x.alive_days ?? 0
  }})),
  ["law_id", "status", "adoption_rate", "strength", "alive_days"]
);

document.getElementById("retired_table").innerHTML = toTable(
  (D.retired || []).map(x => ({{
    timestamp: x.timestamp || "",
    law_id: x.law_id || "",
    adoption_rate: Number(x.adoption_rate || 0).toFixed(3),
    alive_days: x.alive_days ?? 0,
    reason: x.reason || ""
  }})),
  ["timestamp", "law_id", "adoption_rate", "alive_days", "reason"]
);
</script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build insight law drift dashboard.")
    parser.add_argument("--summary-json", default="no_stall/research/law_drift_summary.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/law_drift_history.jsonl")
    parser.add_argument("--retired-jsonl", default="no_stall/research/law_drift_retired.jsonl")
    parser.add_argument("--output-html", default="no_stall/research/insight_law_drift_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/research/insight_law_drift_dashboard_data.json")
    args = parser.parse_args()

    summary = _read_json(Path(args.summary_json))
    history_rows = _read_jsonl(Path(args.history_jsonl))
    retired_rows = _read_jsonl(Path(args.retired_jsonl))
    payload = build_payload(summary, history_rows, retired_rows)

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(
        render_html(payload, args.summary_json, args.history_jsonl, args.retired_jsonl),
        encoding="utf-8",
    )
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")


if __name__ == "__main__":
    main()
