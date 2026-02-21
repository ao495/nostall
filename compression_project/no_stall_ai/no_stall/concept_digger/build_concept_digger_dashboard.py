"""Build Concept-Digger dashboard from concept pool and draft logs."""

from __future__ import annotations

import argparse
import json
from collections import Counter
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


def build_payload(pool_rows: List[Dict[str, Any]], draft_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    ts = [str(r.get("timestamp", "")) for r in pool_rows]
    conf = [_f(r.get("confidence"), 0.0) for r in pool_rows]
    q = [_f((r.get("evaluation", {}) if isinstance(r.get("evaluation"), dict) else {}).get("quality_score"), 0.0) for r in pool_rows]
    status = [str((r.get("evaluation", {}) if isinstance(r.get("evaluation"), dict) else {}).get("status", "observe")) for r in pool_rows]
    status_counter = Counter(status)

    view_counter = Counter(str(r.get("view", "unknown")) for r in draft_rows)
    novelty = [_f((r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {}).get("novelty"), 0.0) for r in draft_rows]
    consistency = [_f((r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {}).get("consistency"), 0.0) for r in draft_rows]
    complexity = [_f((r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {}).get("complexity"), 0.0) for r in draft_rows]
    evidence = [_f((r.get("metrics", {}) if isinstance(r.get("metrics"), dict) else {}).get("evidence_strength"), 0.0) for r in draft_rows]

    return {
        "pool_count": len(pool_rows),
        "draft_count": len(draft_rows),
        "timestamp": ts,
        "confidence": conf,
        "quality": q,
        "status_distribution": {"x": list(status_counter.keys()), "y": [status_counter[k] for k in status_counter.keys()]},
        "view_distribution": {"x": list(view_counter.keys()), "y": [view_counter[k] for k in view_counter.keys()]},
        "draft_metrics_avg": {
            "novelty": (sum(novelty) / len(novelty)) if novelty else 0.0,
            "consistency": (sum(consistency) / len(consistency)) if consistency else 0.0,
            "complexity": (sum(complexity) / len(complexity)) if complexity else 0.0,
            "evidence_strength": (sum(evidence) / len(evidence)) if evidence else 0.0,
        },
    }


def render_html(payload: Dict[str, Any], pool_src: str, draft_src: str) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Concept-Digger Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f4fbf9;
      --card: #ffffff;
      --line: #d6ebe5;
      --ink: #1b2723;
    }}
    body {{
      margin: 0;
      background: linear-gradient(180deg, #e9f9f3 0%, var(--bg) 50%);
      color: var(--ink);
      font-family: "Segoe UI", "Yu Gothic UI", sans-serif;
    }}
    .wrap {{
      max-width: 1320px;
      margin: 24px auto;
      padding: 0 16px 24px;
    }}
    .head {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 14px;
      margin-bottom: 12px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 12px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 12px;
      padding: 8px;
      min-height: 300px;
    }}
    @media (min-width: 980px) {{
      .grid {{ grid-template-columns: 1fr 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="head">
      <h2>NoStall Concept-Digger Dashboard</h2>
      <div>concept_pool: {pool_src}</div>
      <div>concept_draft: {draft_src}</div>
      <div>pool_count: <span id="pool_count"></span> / draft_count: <span id="draft_count"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="quality_plot"></div></div>
      <div class="card"><div id="status_plot"></div></div>
      <div class="card"><div id="view_plot"></div></div>
      <div class="card"><div id="metric_plot"></div></div>
    </div>
  </div>
  <script>
    const D = {data};
    document.getElementById("pool_count").textContent = D.pool_count;
    document.getElementById("draft_count").textContent = D.draft_count;
    const base = {{
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      margin: {{ l: 50, r: 16, t: 44, b: 48 }},
      xaxis: {{ tickangle: -20, gridcolor: "#e6f4ef" }},
      yaxis: {{ gridcolor: "#e6f4ef" }},
      font: {{ family: "Segoe UI, Yu Gothic UI, sans-serif", color: "#1b2723" }}
    }};

    Plotly.newPlot("quality_plot", [
      {{ x: D.timestamp, y: D.confidence, mode: "lines+markers", name: "confidence", line: {{ color: "#208060", width: 3 }} }},
      {{ x: D.timestamp, y: D.quality, mode: "lines+markers", name: "quality_score", line: {{ color: "#2d5f9a", width: 3 }} }}
    ], {{ ...base, title: "essence confidence & quality trend" }}, {{responsive: true}});

    Plotly.newPlot("status_plot", [{{
      x: D.status_distribution.x,
      y: D.status_distribution.y,
      type: "bar",
      marker: {{ color: "#7464a8" }}
    }}], {{ ...base, title: "evaluation status distribution" }}, {{responsive: true}});

    Plotly.newPlot("view_plot", [{{
      x: D.view_distribution.x,
      y: D.view_distribution.y,
      type: "bar",
      marker: {{ color: "#2f9089" }}
    }}], {{ ...base, title: "draft view distribution" }}, {{responsive: true}});

    Plotly.newPlot("metric_plot", [{{
      x: ["novelty", "consistency", "complexity", "evidence_strength"],
      y: [D.draft_metrics_avg.novelty, D.draft_metrics_avg.consistency, D.draft_metrics_avg.complexity, D.draft_metrics_avg.evidence_strength],
      type: "bar",
      marker: {{ color: "#de7e00" }}
    }}], {{ ...base, title: "draft metric averages" }}, {{responsive: true}});
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Concept-Digger dashboard.")
    parser.add_argument("--pool-jsonl", default="no_stall/concept_digger/concept_pool.jsonl")
    parser.add_argument("--draft-jsonl", default="no_stall/concept_digger/concept_draft.jsonl")
    parser.add_argument("--output-html", default="no_stall/concept_digger/dashboard/concept_digger_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/concept_digger/dashboard/concept_digger_data.json")
    args = parser.parse_args()

    pool_rows = _read_jsonl(Path(args.pool_jsonl))
    draft_rows = _read_jsonl(Path(args.draft_jsonl))
    if not pool_rows and not draft_rows:
        raise SystemExit("No concept pool or draft rows found.")

    payload = build_payload(pool_rows, draft_rows)
    html = render_html(payload, args.pool_jsonl, args.draft_jsonl)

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
