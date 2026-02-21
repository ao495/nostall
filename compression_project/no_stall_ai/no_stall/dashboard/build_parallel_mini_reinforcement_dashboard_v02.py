from __future__ import annotations

import argparse
import json
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _safe_bool(v: Any) -> bool:
    return bool(v)


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            rows.append(obj)
    return rows


def _filter_rows_window(rows: List[Dict[str, Any]], window_days: int) -> List[Dict[str, Any]]:
    if window_days <= 0:
        return rows
    cutoff = datetime.now(timezone.utc) - timedelta(days=window_days)
    filtered: List[Dict[str, Any]] = []
    for row in rows:
        ts = row.get("timestamp")
        if not isinstance(ts, str):
            continue
        try:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if dt >= cutoff:
            filtered.append(row)
    return filtered


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    if not recent:
        return {
            "window_days": window_days,
            "sample_count": 0,
            "latest_global_c_index": 0.0,
            "avg_global_c_index": 0.0,
            "fallback_rate": 0.0,
            "avg_dropped_views_count": 0.0,
            "labels": [],
            "global_c_index_series": [],
            "fallback_series": [],
            "dropped_views_series": [],
        }
    labels = [str(x.get("timestamp", ""))[:10] for x in recent]
    c_series = [_safe_float(x.get("global_c_index", 0.0), 0.0) for x in recent]
    fallback_series = [1 if _safe_bool(x.get("fallback_used", False)) else 0 for x in recent]
    dropped_series = [int(_safe_float(x.get("dropped_views_count", 0), 0.0)) for x in recent]
    return {
        "window_days": window_days,
        "sample_count": len(recent),
        "latest_global_c_index": c_series[-1],
        "avg_global_c_index": (sum(c_series) / len(c_series)),
        "fallback_rate": (sum(fallback_series) / len(fallback_series)),
        "avg_dropped_views_count": (sum(dropped_series) / len(dropped_series)),
        "labels": labels,
        "global_c_index_series": c_series,
        "fallback_series": fallback_series,
        "dropped_views_series": dropped_series,
    }


def moving_average(values: List[float], k: int) -> List[float]:
    if k <= 0 or len(values) < k:
        return []
    return [statistics.mean(values[i - k + 1 : i + 1]) for i in range(k - 1, len(values))]


def build_parallel_mini_reinforcement_dashboard(
    history_jsonl: str,
    output_html: str,
    output_json: str = "",
    window_days: int = 7,
) -> Dict[str, Any]:
    rows = _load_jsonl(Path(history_jsonl))
    windows = sorted({7, 30, int(window_days)})
    windows_summary = {str(w): _build_window_summary(rows, w) for w in windows}
    thresholds = {
        "c_index": {"warning": 0.5, "critical": 0.3},
        "fallback_rate": {"warning": 0.3, "critical": 0.5},
        "dropped_views": {"warning": 2, "critical": 4},
    }
    moving_average_by_window: Dict[str, Dict[str, Any]] = {}
    for key, win in windows_summary.items():
        c_values = [float(x) for x in win.get("global_c_index_series", [])]
        f_values = [float(x) for x in win.get("fallback_series", [])]
        d_values = [float(x) for x in win.get("dropped_views_series", [])]
        moving_average_by_window[key] = {
            "c_index": {"ma3": moving_average(c_values, 3), "ma5": moving_average(c_values, 5)},
            "fallback_rate": {"ma3": moving_average(f_values, 3)},
            "dropped_views": {"ma3": moving_average(d_values, 3)},
        }
    active_key = str(int(window_days))
    active = windows_summary.get(active_key, _build_window_summary(rows, int(window_days)))
    summary = {
        "window_days": int(window_days),
        "windows": windows_summary,
        "thresholds": thresholds,
        "moving_average": moving_average_by_window,
        **active,
    }
    data_json = json.dumps(windows_summary, ensure_ascii=False)
    ma_json = json.dumps(moving_average_by_window, ensure_ascii=False)
    thresholds_json = json.dumps(thresholds, ensure_ascii=False)

    html = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Parallel Mini Reinforcement Dashboard v0.2</title>
  <style>
    body {{ font-family: "Segoe UI", "Yu Gothic UI", sans-serif; background:#f7f8fb; margin:0; padding:16px; }}
    .card {{ background:#fff; border:1px solid #d9dce5; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .kpi {{ display:grid; grid-template-columns: repeat(4, minmax(150px, 1fr)); gap:10px; }}
    .kpi .item {{ background:#f3f6fc; border:1px solid #d6deef; border-radius:8px; padding:10px; }}
    table {{ width:100%; border-collapse: collapse; font-size:12px; }}
    th, td {{ border-bottom:1px solid #e5e7eb; text-align:left; padding:6px; }}
    th {{ background:#eef2ff; }}
    .toolbar {{ display:flex; gap:8px; margin-bottom:8px; }}
    .btn {{ border:1px solid #cfd5e3; background:#fff; border-radius:8px; padding:6px 10px; cursor:pointer; }}
    .btn.active {{ background:#2f5fa8; color:#fff; border-color:#2f5fa8; }}
    canvas {{ width:100%; max-width:1100px; height:180px; border:1px solid #e5e7eb; border-radius:8px; background:#fff; margin-bottom:8px; }}
  </style>
</head>
<body>
  <div class="card">
    <h3>Mini Reinforcement Trend (v0.2)</h3>
    <div class="toolbar">
      <button id="window-7" class="btn">7d</button>
      <button id="window-30" class="btn">30d</button>
    </div>
    <div id="headline">window_days: {summary["window_days"]} / sample_count: {summary["sample_count"]}</div>
  </div>
  <div class="card kpi">
    <div class="item"><b>latest_global_c_index</b><div id="kpi-latest">{summary["latest_global_c_index"]:.4f}</div></div>
    <div class="item"><b>avg_global_c_index</b><div id="kpi-avg">{summary["avg_global_c_index"]:.4f}</div></div>
    <div class="item"><b>fallback_rate</b><div id="kpi-fallback">{summary["fallback_rate"]:.4f}</div></div>
    <div class="item"><b>avg_dropped_views_count</b><div id="kpi-dropped">{summary["avg_dropped_views_count"]:.4f}</div></div>
  </div>
  <div class="card">
    <h4>Trend Charts</h4>
    <canvas id="chart-cindex" width="1100" height="180"></canvas>
    <canvas id="chart-fallback" width="1100" height="180"></canvas>
    <canvas id="chart-dropped" width="1100" height="180"></canvas>
  </div>
  <div class="card">
    <h4>Detail Table</h4>
    <table>
      <tr><th>date</th><th>global_c_index</th><th>fallback</th><th>dropped_views_count</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    const MA = {ma_json};
    const THRESHOLDS = {thresholds_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawLine(canvasId, values, maxValue, color) {{
      const canvas = document.getElementById(canvasId);
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!values || values.length === 0) return;
      const pad = 20;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      ctx.strokeStyle = "#d1d5db";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pad, pad + h);
      ctx.lineTo(pad + w, pad + h);
      ctx.stroke();
      ctx.strokeStyle = color;
      ctx.lineWidth = 2;
      ctx.beginPath();
      values.forEach((v, i) => {{
        const x = pad + (values.length === 1 ? 0 : (w * i / (values.length - 1)));
        const y = pad + h - (Math.max(0, Math.min(maxValue, v)) / maxValue) * h;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();
    }}

    function drawOverlayLine(canvasId, values, maxValue, color, dash) {{
      const canvas = document.getElementById(canvasId);
      const ctx = canvas.getContext("2d");
      if (!values || values.length === 0) return;
      const pad = 20;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.5;
      ctx.setLineDash(dash || []);
      ctx.beginPath();
      values.forEach((v, i) => {{
        const x = pad + (values.length === 1 ? 0 : (w * i / (values.length - 1)));
        const y = pad + h - (Math.max(0, Math.min(maxValue, v)) / maxValue) * h;
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();
      ctx.setLineDash([]);
    }}

    function drawThresholdLine(canvasId, value, maxValue, color) {{
      const canvas = document.getElementById(canvasId);
      const ctx = canvas.getContext("2d");
      const pad = 20;
      const h = canvas.height - pad * 2;
      const y = pad + h - (Math.max(0, Math.min(maxValue, value)) / maxValue) * h;
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      ctx.setLineDash([4, 3]);
      ctx.beginPath();
      ctx.moveTo(pad, y);
      ctx.lineTo(canvas.width - pad, y);
      ctx.stroke();
      ctx.setLineDash([]);
    }}

    function render(windowKey) {{
      const s = DATA[windowKey];
      if (!s) return;
      const ma = MA[windowKey] || {{}};
      active = windowKey;
      document.getElementById("headline").textContent =
        `window_days: ${{s.window_days}} / sample_count: ${{s.sample_count}}`;
      document.getElementById("kpi-latest").textContent = Number(s.latest_global_c_index).toFixed(4);
      document.getElementById("kpi-avg").textContent = Number(s.avg_global_c_index).toFixed(4);
      document.getElementById("kpi-fallback").textContent = Number(s.fallback_rate).toFixed(4);
      document.getElementById("kpi-dropped").textContent = Number(s.avg_dropped_views_count).toFixed(4);

      drawLine("chart-cindex", s.global_c_index_series, 1.0, "#2563eb");
      drawOverlayLine("chart-cindex", (((ma.c_index||{{}}).ma3)||[]), 1.0, "#60a5fa", [3,2]);
      drawOverlayLine("chart-cindex", (((ma.c_index||{{}}).ma5)||[]), 1.0, "#1d4ed8", [1,3]);
      drawThresholdLine("chart-cindex", THRESHOLDS.c_index.warning, 1.0, "#f59e0b");
      drawThresholdLine("chart-cindex", THRESHOLDS.c_index.critical, 1.0, "#dc2626");

      drawLine("chart-fallback", s.fallback_series, 1.0, "#dc2626");
      drawOverlayLine("chart-fallback", (((ma.fallback_rate||{{}}).ma3)||[]), 1.0, "#fca5a5", [3,2]);
      drawThresholdLine("chart-fallback", THRESHOLDS.fallback_rate.warning, 1.0, "#f59e0b");
      drawThresholdLine("chart-fallback", THRESHOLDS.fallback_rate.critical, 1.0, "#dc2626");

      const maxDropped = Math.max(1, ...s.dropped_views_series, 1);
      drawLine("chart-dropped", s.dropped_views_series, maxDropped, "#7c3aed");
      drawOverlayLine("chart-dropped", (((ma.dropped_views||{{}}).ma3)||[]), maxDropped, "#c4b5fd", [3,2]);
      drawThresholdLine("chart-dropped", THRESHOLDS.dropped_views.warning, maxDropped, "#f59e0b");
      drawThresholdLine("chart-dropped", THRESHOLDS.dropped_views.critical, maxDropped, "#dc2626");

      const body = document.getElementById("table-body");
      body.innerHTML = "";
      for (let i = 0; i < s.labels.length; i++) {{
        const tr = document.createElement("tr");
        tr.innerHTML =
          `<td>${{s.labels[i]}}</td><td>${{Number(s.global_c_index_series[i]).toFixed(4)}}</td><td>${{s.fallback_series[i]}}</td><td>${{s.dropped_views_series[i]}}</td>`;
        body.appendChild(tr);
      }}

      const b7 = document.getElementById("window-7");
      const b30 = document.getElementById("window-30");
      if (b7) b7.classList.toggle("active", windowKey === "7");
      if (b30) b30.classList.toggle("active", windowKey === "30");
    }}

    document.getElementById("window-7")?.addEventListener("click", () => render("7"));
    document.getElementById("window-30")?.addEventListener("click", () => render("30"));
    render(active);
  </script>
</body>
</html>
"""
    out_html = Path(output_html)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")

    if output_json:
        out_json = Path(output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"parallel_mini_reinforcement_dashboard={out_html}")
    if output_json:
        print(f"parallel_mini_reinforcement_summary={output_json}")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Build parallel mini reinforcement trend dashboard")
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", default="")
    parser.add_argument("--window-days", type=int, default=7)
    args = parser.parse_args()
    build_parallel_mini_reinforcement_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
