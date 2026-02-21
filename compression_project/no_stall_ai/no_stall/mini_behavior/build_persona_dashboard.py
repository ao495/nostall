"""Build persona dashboard from persona profile report."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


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


def build_payload(profile: Dict[str, Any], history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    profiles = profile.get("mini_profiles", [])
    mini_ids = [str(p.get("mini_id", "mini_unknown")) for p in profiles]
    stable = [_f(p.get("persona_scores", {}).get("Stable"), 0.0) for p in profiles]
    deep = [_f(p.get("persona_scores", {}).get("Deep"), 0.0) for p in profiles]
    fast = [_f(p.get("persona_scores", {}).get("Fast"), 0.0) for p in profiles]
    robust = [_f(p.get("persona_scores", {}).get("Robust"), 0.0) for p in profiles]
    primary = [str(p.get("primary_persona", "")) for p in profiles]
    dist = profile.get("persona_distribution", {})
    dist_x = list(dist.keys())
    dist_y = [dist[k] for k in dist_x]

    ts = [str(r.get("timestamp", "")) for r in history_rows]
    stable_h = [_f(r.get("Stable"), 0.0) for r in history_rows]
    deep_h = [_f(r.get("Deep"), 0.0) for r in history_rows]
    fast_h = [_f(r.get("Fast"), 0.0) for r in history_rows]
    robust_h = [_f(r.get("Robust"), 0.0) for r in history_rows]
    mini_h = [str(r.get("mini_id", "")) for r in history_rows]

    return {
        "generated_utc": profile.get("generated_utc", ""),
        "source_rows": profile.get("source_rows", 0),
        "mini_ids": mini_ids,
        "primary_persona": primary,
        "scores": {
            "Stable": stable,
            "Deep": deep,
            "Fast": fast,
            "Robust": robust,
        },
        "distribution": {"x": dist_x, "y": dist_y},
        "history": {
            "timestamp": ts,
            "mini_id": mini_h,
            "Stable": stable_h,
            "Deep": deep_h,
            "Fast": fast_h,
            "Robust": robust_h,
        },
    }


def render_html(payload: Dict[str, Any], source_path: str) -> str:
    data_json = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Persona Dashboard</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {{
      --bg: #f8f5ff;
      --card: #ffffff;
      --line: #e4dbf0;
      --ink: #1f1c28;
    }}
    body {{
      margin: 0;
      background: linear-gradient(180deg, #f2ebff 0%, var(--bg) 55%);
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
      <h2>NoStall Mini Persona Dashboard</h2>
      <div>source: {source_path}</div>
      <div>mini_count: <span id="mini_count"></span> / source_rows: <span id="source_rows"></span></div>
    </div>
    <div class="grid">
      <div class="card"><div id="dist_plot"></div></div>
      <div class="card"><div id="scores_plot"></div></div>
      <div class="card"><div id="radar_plot"></div></div>
      <div class="card"><div id="history_plot"></div></div>
    </div>
  </div>
  <script>
    const D = {data_json};
    document.getElementById("mini_count").textContent = D.mini_ids.length;
    document.getElementById("source_rows").textContent = D.source_rows;
    const base = {{
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      margin: {{ l: 50, r: 16, t: 44, b: 48 }},
      xaxis: {{ tickangle: -20, gridcolor: "#efe8f7" }},
      yaxis: {{ gridcolor: "#efe8f7" }},
      font: {{ family: "Segoe UI, Yu Gothic UI, sans-serif", color: "#1f1c28" }}
    }};

    Plotly.newPlot("dist_plot", [{{
      x: D.distribution.x, y: D.distribution.y, type: "bar",
      marker: {{ color: "#6f4a8e" }}
    }}], {{ ...base, title: "persona distribution" }}, {{responsive: true}});

    Plotly.newPlot("scores_plot", [
      {{ x: D.mini_ids, y: D.scores.Stable, type: "bar", name: "Stable" }},
      {{ x: D.mini_ids, y: D.scores.Deep, type: "bar", name: "Deep" }},
      {{ x: D.mini_ids, y: D.scores.Fast, type: "bar", name: "Fast" }},
      {{ x: D.mini_ids, y: D.scores.Robust, type: "bar", name: "Robust" }}
    ], {{ ...base, barmode: "group", title: "mini persona scores" }}, {{responsive: true}});

    const radarTraces = D.mini_ids.map((mini, i) => ({{
      type: "scatterpolar",
      r: [D.scores.Stable[i], D.scores.Deep[i], D.scores.Fast[i], D.scores.Robust[i], D.scores.Stable[i]],
      theta: ["Stable", "Deep", "Fast", "Robust", "Stable"],
      fill: "toself",
      name: mini
    }}));
    Plotly.newPlot("radar_plot", radarTraces, {{
      ...base,
      title: "persona radar by mini",
      polar: {{ radialaxis: {{ visible: true, range: [0, 1] }} }}
    }}, {{responsive: true}});

    Plotly.newPlot("history_plot", [
      {{ x: D.history.timestamp, y: D.history.Stable, mode: "lines+markers", name: "Stable" }},
      {{ x: D.history.timestamp, y: D.history.Deep, mode: "lines+markers", name: "Deep" }},
      {{ x: D.history.timestamp, y: D.history.Fast, mode: "lines+markers", name: "Fast" }},
      {{ x: D.history.timestamp, y: D.history.Robust, mode: "lines+markers", name: "Robust" }}
    ], {{ ...base, title: "persona score history" }}, {{responsive: true}});
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build persona dashboard from persona profile JSON.")
    parser.add_argument("--profile-json", default="no_stall/mini_behavior/persona_profiles.json")
    parser.add_argument("--history-jsonl", default="no_stall/mini_behavior/persona_history.jsonl")
    parser.add_argument("--output-html", default="no_stall/mini_behavior/dashboard/persona_dashboard.html")
    parser.add_argument("--output-json", default="no_stall/mini_behavior/dashboard/persona_data.json")
    args = parser.parse_args()

    profile = _load_json(Path(args.profile_json))
    history = _read_jsonl(Path(args.history_jsonl))
    payload = build_payload(profile, history)
    html = render_html(payload, args.profile_json)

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
