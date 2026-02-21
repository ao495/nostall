"""Build Mini Behavior dashboard from behavior JSONL logs."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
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


def _f(v: Any, default: float = 0.0) -> float:
    try:
        if v is None:
            return default
        return float(v)
    except (TypeError, ValueError):
        return default


def _i(v: Any, default: int = 0) -> int:
    try:
        if v is None:
            return default
        return int(v)
    except (TypeError, ValueError):
        return default


def build_series(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    timestamps = [str(r.get("timestamp", "")) for r in rows]
    latency = [_f(r.get("latency"), 0.0) for r in rows]
    drift = [_f(r.get("drift_sensitivity"), 0.0) for r in rows]
    retry = [_i(r.get("retry_count"), 0) for r in rows]
    depth = [_i(r.get("reasoning_depth"), 0) for r in rows]
    redundant = [_f(r.get("redundant_step_ratio"), 0.0) for r in rows]
    variability = [_f(r.get("outcome_variability"), 0.0) for r in rows]
    mini_ids = [str(r.get("mini_id", "unknown")) for r in rows]
    task_types = [str(r.get("task_type", "unknown")) for r in rows]

    retry_counter = Counter(retry)
    depth_counter = Counter(depth)

    heat_sum: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    heat_cnt: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for m, t, val in zip(mini_ids, task_types, variability):
        heat_sum[m][t] += val
        heat_cnt[m][t] += 1

    minis = sorted(heat_sum.keys()) or ["unknown"]
    tasks = sorted({t for m in minis for t in heat_sum[m].keys()}) or ["unknown"]
    heat_z = []
    for m in minis:
        row = []
        for t in tasks:
            c = heat_cnt[m][t]
            row.append((heat_sum[m][t] / c) if c > 0 else 0.0)
        heat_z.append(row)

    return {
        "timestamps": timestamps,
        "latency": latency,
        "drift": drift,
        "retry": retry,
        "depth": depth,
        "redundant": redundant,
        "variability": variability,
        "retry_dist": {
            "x": [str(k) for k in sorted(retry_counter.keys())],
            "y": [retry_counter[k] for k in sorted(retry_counter.keys())],
        },
        "depth_dist": {
            "x": [str(k) for k in sorted(depth_counter.keys())],
            "y": [depth_counter[k] for k in sorted(depth_counter.keys())],
        },
        "heatmap": {
            "x": tasks,
            "y": minis,
            "z": heat_z,
        },
    }


def render_html(series: Dict[str, Any], source_path: str) -> str:
    data_json = json.dumps(series, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Mini Behavior Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f6f4fb;
      --card: #ffffff;
      --ink: #1d1b22;
      --line: #ddd8e8;
    }}
    body {{
      margin: 0;
      background: linear-gradient(180deg, #f0ecff 0%, var(--bg) 50%);
      color: var(--ink);
      font-family: "Segoe UI", "Yu Gothic UI", sans-serif;
    }}
    .wrap {{
      max-width: 1320px;
      margin: 22px auto;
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
      min-height: 280px;
    }}
    @media (min-width: 980px) {{
      .grid {{
        grid-template-columns: 1fr 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="head">
      <h2>NoStall Mini Behavior Dashboard</h2>
      <div>source: {source_path}</div>
      <div>records: <span id="records"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="latency_plot"></div></div>
      <div class="card"><div id="drift_plot"></div></div>
      <div class="card"><div id="retry_plot"></div></div>
      <div class="card"><div id="depth_plot"></div></div>
      <div class="card"><div id="redundant_plot"></div></div>
      <div class="card"><div id="cluster_plot"></div></div>
      <div class="card"><div id="heatmap_plot"></div></div>
    </div>
  </div>
  <script>
    const S = {data_json};
    document.getElementById("records").textContent = S.timestamps.length;
    const base = {{
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      margin: {{ l: 50, r: 16, t: 44, b: 48 }},
      xaxis: {{ tickangle: -20, gridcolor: "#ebe6f4" }},
      yaxis: {{ gridcolor: "#ebe6f4" }},
      font: {{ family: "Segoe UI, Yu Gothic UI, sans-serif", color: "#1d1b22" }}
    }};

    Plotly.newPlot("latency_plot", [{{
      x: S.timestamps, y: S.latency, mode: "lines+markers", name: "latency",
      line: {{ color: "#225ea8", width: 3 }}
    }}], {{ ...base, title: "latency trend (sec)" }}, {{responsive: true}});

    Plotly.newPlot("drift_plot", [{{
      x: S.timestamps, y: S.drift, mode: "lines+markers", name: "drift_sensitivity",
      line: {{ color: "#de7e00", width: 3 }}
    }}], {{ ...base, title: "drift sensitivity trend" }}, {{responsive: true}});

    Plotly.newPlot("retry_plot", [{{
      x: S.retry_dist.x, y: S.retry_dist.y, type: "bar", name: "retry_count",
      marker: {{ color: "#7a5195" }}
    }}], {{ ...base, title: "retry distribution", xaxis: {{ ...base.xaxis, title: "retry_count" }} }}, {{responsive: true}});

    Plotly.newPlot("depth_plot", [{{
      x: S.depth_dist.x, y: S.depth_dist.y, type: "bar", name: "reasoning_depth",
      marker: {{ color: "#4f7d3c" }}
    }}], {{ ...base, title: "reasoning depth histogram", xaxis: {{ ...base.xaxis, title: "depth" }} }}, {{responsive: true}});

    Plotly.newPlot("redundant_plot", [{{
      x: S.timestamps, y: S.redundant, mode: "lines+markers", name: "redundant_step_ratio",
      line: {{ color: "#b24747", width: 3 }}
    }}], {{ ...base, title: "redundant step ratio trend" }}, {{responsive: true}});

    Plotly.newPlot("cluster_plot", [{{
      x: S.latency,
      y: S.drift,
      mode: "markers",
      marker: {{ size: S.retry.map(r => 6 + r * 3), color: S.depth, colorscale: "Viridis", showscale: true }},
      text: S.timestamps,
      name: "behavior clusters"
    }}], {{
      ...base,
      title: "behavior clusters (latency x drift)",
      xaxis: {{ title: "latency", gridcolor: "#ebe6f4" }},
      yaxis: {{ title: "drift_sensitivity", gridcolor: "#ebe6f4" }}
    }}, {{responsive: true}});

    Plotly.newPlot("heatmap_plot", [{{
      x: S.heatmap.x,
      y: S.heatmap.y,
      z: S.heatmap.z,
      type: "heatmap",
      colorscale: "YlOrRd"
    }}], {{
      ...base,
      title: "outcome variability heatmap (mini x task)"
    }}, {{responsive: true}});
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build behavior dashboard from mini behavior logs.")
    parser.add_argument("--input", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--output-html", default="no_stall/mini_behavior/dashboard/behavior_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/mini_behavior/dashboard/behavior_data.json")
    args = parser.parse_args()

    input_path = Path(args.input)
    rows = _read_jsonl(input_path)
    if not rows:
        raise SystemExit(f"No valid behavior rows: {input_path}")

    series = build_series(rows)
    html = render_html(series, str(input_path))

    out_html = Path(args.output_html)
    out_json = Path(args.output_json)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.parent.mkdir(parents=True, exist_ok=True)

    out_html.write_text(html, encoding="utf-8")
    out_json.write_text(json.dumps(series, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"dashboard_html={out_html}")
    print(f"dashboard_json={out_json}")
    print(f"rows={len(rows)}")


if __name__ == "__main__":
    main()
