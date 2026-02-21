"""Build mini math research dashboard from JSONL logs."""

from __future__ import annotations

import argparse
import json
from collections import Counter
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


def _to_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def build_series(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    timestamps = [str(r.get("timestamp", "")) for r in rows]
    depth = [_to_int(r.get("exploration_depth"), _to_int(r.get("length"), 0)) for r in rows]
    halt_like_flags = [1 if bool(r.get("halt_like", False)) else 0 for r in rows]
    monotonicity = [str(r.get("monotonicity", "none")) for r in rows]
    growth_pattern = [str(r.get("growth_pattern", "irregular")) for r in rows]

    monotonic_counter = Counter(monotonicity)
    growth_counter = Counter(growth_pattern)
    halt_counter = Counter(["halt_like" if x else "non_halt_like" for x in halt_like_flags])

    cumulative_discoveries = list(range(1, len(rows) + 1))

    return {
        "timestamps": timestamps,
        "exploration_depth": depth,
        "halt_like_flags": halt_like_flags,
        "cumulative_discoveries": cumulative_discoveries,
        "halt_distribution": {
            "labels": list(halt_counter.keys()),
            "values": [halt_counter[k] for k in halt_counter.keys()],
        },
        "monotonicity_distribution": {
            "labels": list(monotonic_counter.keys()),
            "values": [monotonic_counter[k] for k in monotonic_counter.keys()],
        },
        "growth_distribution": {
            "labels": list(growth_counter.keys()),
            "values": [growth_counter[k] for k in growth_counter.keys()],
        },
    }


def render_html(series: Dict[str, Any], source_path: str) -> str:
    data_json = json.dumps(series, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Mini Math Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f4f6f8;
      --card: #ffffff;
      --ink: #1a1f29;
      --line: #d8dee8;
    }}
    body {{
      margin: 0;
      background: linear-gradient(180deg, #eff5ff 0%, var(--bg) 40%);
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
      border-radius: 12px;
      padding: 16px;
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
      <h2>NoStall Mini Math Research Dashboard</h2>
      <div>source: {source_path}</div>
      <div>records: <span id="records"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="halt_plot"></div></div>
      <div class="card"><div id="depth_plot"></div></div>
      <div class="card"><div id="growth_plot"></div></div>
      <div class="card"><div id="monotonic_plot"></div></div>
      <div class="card"><div id="cumulative_plot"></div></div>
    </div>
  </div>
<script>
const S = {data_json};
document.getElementById("records").textContent = S.timestamps.length;
const base = {{
  paper_bgcolor: "rgba(0,0,0,0)",
  plot_bgcolor: "rgba(0,0,0,0)",
  margin: {{ l: 50, r: 16, t: 44, b: 48 }},
  xaxis: {{ tickangle: -20, gridcolor: "#e7edf5" }},
  yaxis: {{ gridcolor: "#e7edf5" }},
  font: {{ family: "Segoe UI, Yu Gothic UI, sans-serif", color: "#1a1f29" }}
}};

Plotly.newPlot("halt_plot", [{{
  x: S.halt_distribution.labels, y: S.halt_distribution.values, type: "bar",
  marker: {{ color: ["#4f7cac", "#df6f4f"] }}
}}], {{ ...base, title: "halt-like vs non-halt-like" }}, {{responsive: true}});

Plotly.newPlot("depth_plot", [{{
  x: S.timestamps, y: S.exploration_depth, mode: "lines+markers",
  line: {{ color: "#1f5b8f", width: 3 }},
  name: "exploration_depth"
}}], {{ ...base, title: "exploration depth trend", xaxis: {{ ...base.xaxis, title: "timestamp" }} }}, {{responsive: true}});

Plotly.newPlot("growth_plot", [{{
  x: S.growth_distribution.labels, y: S.growth_distribution.values, type: "bar",
  marker: {{ color: "#498467" }}
}}], {{ ...base, title: "growth pattern distribution" }}, {{responsive: true}});

Plotly.newPlot("monotonic_plot", [{{
  x: S.monotonicity_distribution.labels, y: S.monotonicity_distribution.values, type: "bar",
  marker: {{ color: "#7a5ea6" }}
}}], {{ ...base, title: "monotonicity distribution" }}, {{responsive: true}});

Plotly.newPlot("cumulative_plot", [{{
  x: S.timestamps, y: S.cumulative_discoveries, mode: "lines+markers",
  line: {{ color: "#de7e00", width: 3 }},
  name: "cumulative discoveries"
}}], {{ ...base, title: "cumulative discoveries", xaxis: {{ ...base.xaxis, title: "timestamp" }} }}, {{responsive: true}});
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build mini math dashboard from JSONL results.")
    parser.add_argument(
        "--input",
        default="no_stall/mini_math/mini_math_results.jsonl",
        help="Input JSONL from math_explorer",
    )
    parser.add_argument(
        "--output-html",
        default="no_stall/mini_math/dashboard/math_research_dashboard.html",
        help="Output HTML path",
    )
    parser.add_argument(
        "--output-json",
        default="no_stall/mini_math/dashboard/math_research_data.json",
        help="Output data JSON path",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    rows = load_jsonl(input_path)
    if not rows:
        raise SystemExit(f"No valid rows found: {input_path}")

    series = build_series(rows)
    html = render_html(series, str(input_path))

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
