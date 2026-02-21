"""Build API law dashboard HTML from auto_accept_report.jsonl."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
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


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def build_series(rows: List[Dict[str, Any]]) -> Dict[str, List[Any]]:
    timestamps = [str(r.get("timestamp", "")) for r in rows]
    rollback_new = [_to_float(r.get("rollback_new"), 0.0) for r in rows]
    cost_new = [_to_float(r.get("cost_new"), 0.0) for r in rows]
    scores = [_to_float(r.get("score"), 0.0) for r in rows]
    accepted = [1 if bool(r.get("accepted", False)) else 0 for r in rows]
    regressions = [int(_to_float(r.get("regression_cases"), 0)) for r in rows]
    coherence_before = [_to_float(r.get("coherence_th_before"), 0.0) for r in rows]
    coherence_after = [_to_float(r.get("coherence_th_after"), 0.0) for r in rows]
    sigma_before = [_to_float(r.get("sigma_th_before"), 0.0) for r in rows]
    sigma_after = [_to_float(r.get("sigma_th_after"), 0.0) for r in rows]
    density_before = [_to_float(r.get("density_min_before"), 0.0) for r in rows]
    density_after = [_to_float(r.get("density_min_after"), 0.0) for r in rows]
    difficulty_before = [_to_float(r.get("difficulty_max_before"), 0.0) for r in rows]
    difficulty_after = [_to_float(r.get("difficulty_max_after"), 0.0) for r in rows]
    redundancy_before = [_to_float(r.get("context_redundancy_min_before"), 0.0) for r in rows]
    redundancy_after = [_to_float(r.get("context_redundancy_min_after"), 0.0) for r in rows]
    return {
        "timestamps": timestamps,
        "rollback_new": rollback_new,
        "cost_new": cost_new,
        "scores": scores,
        "accepted": accepted,
        "regressions": regressions,
        "accepted_rate": (sum(accepted) / len(accepted)) if accepted else 0.0,
        "threshold_trends": {
            "coherence_th_before": coherence_before,
            "coherence_th_after": coherence_after,
            "sigma_th_before": sigma_before,
            "sigma_th_after": sigma_after,
            "density_min_before": density_before,
            "density_min_after": density_after,
        },
        "difficulty_trends": {
            "difficulty_max_before": difficulty_before,
            "difficulty_max_after": difficulty_after,
        },
        "redundancy_trends": {
            "context_redundancy_min_before": redundancy_before,
            "context_redundancy_min_after": redundancy_after,
        },
    }


def render_html(series: Dict[str, List[Any]], source_path: str) -> str:
    data_json = json.dumps(series, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall API Law Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f5f3ef;
      --card: #fffdf8;
      --ink: #1f1f1f;
      --muted: #5a5a5a;
      --line: #ddd4c8;
      --acc1: #0d6e6e;
      --acc2: #c1512f;
      --acc3: #3a7d44;
      --acc4: #725752;
      --acc5: #225ea8;
      --acc6: #de7e00;
    }}
    body {{
      margin: 0;
      background: radial-gradient(circle at 20% -10%, #fff9e8 0%, var(--bg) 50%);
      color: var(--ink);
      font-family: "Segoe UI", "Yu Gothic UI", sans-serif;
    }}
    .wrap {{
      max-width: 1200px;
      margin: 24px auto;
      padding: 0 16px 24px;
    }}
    .head {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 16px;
      margin-bottom: 12px;
    }}
    .meta {{
      color: var(--muted);
      font-size: 13px;
      margin-top: 6px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 12px;
    }}
    .card {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 8px;
      min-height: 280px;
    }}
    @media (min-width: 920px) {{
      .grid {{
        grid-template-columns: 1fr 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="head">
      <h2>NoStall API Law Dashboard</h2>
      <div class="meta">source: {source_path}</div>
      <div class="meta">accepted_rate: <span id="accepted_rate"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="rollback_plot"></div></div>
      <div class="card"><div id="cost_plot"></div></div>
      <div class="card"><div id="score_plot"></div></div>
      <div class="card"><div id="threshold_plot"></div></div>
      <div class="card"><div id="accept_timeline_plot"></div></div>
      <div class="card"><div id="difficulty_trends_plot"></div></div>
      <div class="card"><div id="redundancy_trends_plot"></div></div>
    </div>
  </div>
<script>
const S = {data_json};
document.getElementById("accepted_rate").textContent = (S.accepted_rate * 100).toFixed(1) + "%";

const base = {{
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(0,0,0,0)",
  margin: {{ l: 50, r: 16, t: 44, b: 48 }},
  xaxis: {{ title: "timestamp", tickangle: -20, gridcolor: "#ede5d9" }},
  yaxis: {{ gridcolor: "#ede5d9" }},
  font: {{ family: "Segoe UI, Yu Gothic UI, sans-serif", color: "#1f1f1f" }}
}};

Plotly.newPlot("rollback_plot", [{{
  x: S.timestamps, y: S.rollback_new, mode: "lines+markers", name: "rollback_rate",
  line: {{ color: "#c1512f", width: 3 }}
}}], {{ ...base, title: "rollback_rate (new)" }}, {{responsive: true}});

Plotly.newPlot("cost_plot", [{{
  x: S.timestamps, y: S.cost_new, mode: "lines+markers", name: "cost_reduction_ratio",
  line: {{ color: "#0d6e6e", width: 3 }}
}}], {{ ...base, title: "avg_cost_reduction_ratio (new)" }}, {{responsive: true}});

Plotly.newPlot("score_plot", [{{
  x: S.timestamps, y: S.scores, mode: "lines+markers", name: "improvement_score",
  line: {{ color: "#3a7d44", width: 3 }}
}}], {{ ...base, title: "improvement_score" }}, {{responsive: true}});

Plotly.newPlot("threshold_plot", [
  {{
    x: S.timestamps, y: S.threshold_trends.coherence_th_after, mode: "lines+markers",
    name: "coherence_th(after)", line: {{ color: "#225ea8", width: 2.5 }}
  }},
  {{
    x: S.timestamps, y: S.threshold_trends.sigma_th_after, mode: "lines+markers",
    name: "sigma_th(after)", line: {{ color: "#de7e00", width: 2.5 }}
  }},
  {{
    x: S.timestamps, y: S.threshold_trends.density_min_after, mode: "lines+markers",
    name: "density_min(after)", line: {{ color: "#3a7d44", width: 2.5 }}
  }}
], {{
  ...base,
  title: "threshold trends (after)",
  yaxis: {{ title: "value", rangemode: "tozero", gridcolor: "#ede5d9" }}
}}, {{responsive: true}});

Plotly.newPlot("accept_timeline_plot", [
  {{
    x: S.timestamps, y: S.accepted, mode: "lines+markers", name: "accepted timeline (1/0)",
    line: {{ color: "#725752", width: 3 }}
  }},
  {{
    x: S.timestamps, y: S.regressions, type: "bar", yaxis: "y2",
    name: "regression_cases", marker: {{ color: "#0d6e6e" }}
  }}
], {{
  ...base, title: "acceptance timeline",
  yaxis: {{ title: "accepted", range: [-0.1, 1.1], gridcolor: "#ede5d9" }},
  yaxis2: {{ title: "regressions", overlaying: "y", side: "right", rangemode: "tozero" }}
}}, {{responsive: true}});

Plotly.newPlot("difficulty_trends_plot", [
  {{
    x: S.timestamps, y: S.difficulty_trends.difficulty_max_before, mode: "lines+markers",
    name: "difficulty_max(before)", line: {{ color: "#9bb3d0", width: 2, dash: "dot" }}
  }},
  {{
    x: S.timestamps, y: S.difficulty_trends.difficulty_max_after, mode: "lines+markers",
    name: "difficulty_max(after)", line: {{ color: "#225ea8", width: 3 }}
  }}
], {{
  ...base, title: "difficulty trends",
  yaxis: {{ title: "difficulty_max", rangemode: "tozero", gridcolor: "#ede5d9" }}
}}, {{responsive: true}});

Plotly.newPlot("redundancy_trends_plot", [
  {{
    x: S.timestamps, y: S.redundancy_trends.context_redundancy_min_before, mode: "lines+markers",
    name: "redundancy_min(before)", line: {{ color: "#f2c98a", width: 2, dash: "dot" }}
  }},
  {{
    x: S.timestamps, y: S.redundancy_trends.context_redundancy_min_after, mode: "lines+markers",
    name: "redundancy_min(after)", line: {{ color: "#de7e00", width: 3 }}
  }}
], {{
  ...base, title: "redundancy trends",
  yaxis: {{ title: "context_redundancy_min", rangemode: "tozero", gridcolor: "#ede5d9" }}
}}, {{responsive: true}});
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build API law dashboard HTML from JSONL report.")
    parser.add_argument(
        "--report",
        default="no_stall/ab_test/auto_accept_report.jsonl",
        help="Path to auto_accept_report.jsonl",
    )
    parser.add_argument(
        "--output-html",
        default="no_stall/ab_test/dashboard/api_law_dashboard.html",
        help="Output HTML path",
    )
    parser.add_argument(
        "--output-json",
        default="no_stall/ab_test/dashboard/api_law_data.json",
        help="Output data JSON path",
    )
    args = parser.parse_args()

    report_path = Path(args.report)
    rows = load_jsonl(report_path)
    if not rows:
        raise SystemExit(f"No valid report rows found: {report_path}")

    series = build_series(rows)
    html = render_html(series, str(report_path))

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)

    with out_html.open("w", encoding="utf-8") as f:
        f.write(html)
    with out_json.open("w", encoding="utf-8") as f:
        json.dump(series, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")
    print(f"rows={len(rows)}")


if __name__ == "__main__":
    main()
