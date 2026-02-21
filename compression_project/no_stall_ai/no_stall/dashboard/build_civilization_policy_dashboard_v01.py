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


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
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


def _trend_symbol(label: str) -> str:
    table = {
        "up": "↑",
        "up_fast": "⇈",
        "down": "↓",
        "down_fast": "⇊",
        "flat": "→",
    }
    return table.get(str(label), "·")


def mode_to_color(mode: str) -> str:
    table = {
        "risk_taking": "#2563eb",
        "conservative": "#f59e0b",
        "rebuild_views": "#16a34a",
        "adjust_fuse": "#7c3aed",
        "normal": "#64748b",
        "halt": "#dc2626",
    }
    return table.get(str(mode), "#94a3b8")


def mode_to_value(mode: str) -> int:
    table = {
        "halt": 0,
        "normal": 1,
        "conservative": 2,
        "adjust_fuse": 3,
        "rebuild_views": 4,
        "risk_taking": 5,
    }
    return table.get(str(mode), 1)


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    timeline: List[Dict[str, Any]] = []
    for row in recent:
        plan = row.get("plan", {}) if isinstance(row.get("plan"), dict) else {}
        trend = row.get("trend", {}) if isinstance(row.get("trend"), dict) else {}
        variance = row.get("variance", {}) if isinstance(row.get("variance"), dict) else {}
        mode = str(plan.get("mode", "normal"))
        refine_summary = (
            row.get("zero_inference_refine_summary", {})
            if isinstance(row.get("zero_inference_refine_summary"), dict)
            else {}
        )
        timeline.append(
            {
                "cycle_id": _safe_int(row.get("cycle_id", 0), 0),
                "timestamp": str(row.get("timestamp", "")),
                "plan_mode": mode,
                "plan_color": mode_to_color(mode),
                "plan_value": mode_to_value(mode),
                "plan_score": _safe_float(row.get("plan_score", 0.0), 0.0),
                "safe_mode": _safe_bool(row.get("safe_mode", False)),
                "trend": {
                    "c_index": str(trend.get("c_index", "flat")),
                    "fallback": str(trend.get("fallback", "flat")),
                    "dropped": str(trend.get("dropped", "flat")),
                },
                "trend_symbols": {
                    "c_index": _trend_symbol(str(trend.get("c_index", "flat"))),
                    "fallback": _trend_symbol(str(trend.get("fallback", "flat"))),
                    "dropped": _trend_symbol(str(trend.get("dropped", "flat"))),
                },
                "variance": {
                    "c_index_var": _safe_float(variance.get("c_index_var", 0.0), 0.0),
                    "fallback_var": _safe_float(variance.get("fallback_var", 0.0), 0.0),
                    "dropped_var": _safe_float(variance.get("dropped_var", 0.0), 0.0),
                },
                "zero_refine": {
                    "iterations": _safe_int(refine_summary.get("iterations", 0), 0),
                    "initial_drift": _safe_float(refine_summary.get("initial_drift", 1.0), 1.0),
                    "final_drift": _safe_float(refine_summary.get("final_drift", 1.0), 1.0),
                    "drift_delta": _safe_float(refine_summary.get("drift_delta", 0.0), 0.0),
                },
            }
        )

    labels = [str(x.get("timestamp", ""))[:10] for x in timeline]
    plan_scores = [_safe_float(x.get("plan_score", 0.0), 0.0) for x in timeline]
    variance_band = [_safe_float((x.get("variance") or {}).get("c_index_var", 0.0), 0.0) for x in timeline]
    refine_iterations = [_safe_int((x.get("zero_refine") or {}).get("iterations", 0), 0) for x in timeline]
    refine_final_drift = [
        _safe_float((x.get("zero_refine") or {}).get("final_drift", 1.0), 1.0) for x in timeline
    ]
    refine_drift_delta = [
        _safe_float((x.get("zero_refine") or {}).get("drift_delta", 0.0), 0.0) for x in timeline
    ]
    safe_count = sum(1 for x in timeline if _safe_bool(x.get("safe_mode", False)))
    latest = timeline[-1] if timeline else {}
    return {
        "window_days": window_days,
        "sample_count": len(timeline),
        "timeline": timeline,
        "labels": labels,
        "plan_score_series": plan_scores,
        "variance_band_series": variance_band,
        "refine_iterations_series": refine_iterations,
        "refine_final_drift_series": refine_final_drift,
        "refine_drift_delta_series": refine_drift_delta,
        "safe_mode_count": safe_count,
        "latest_plan_mode": str(latest.get("plan_mode", "normal")),
        "latest_refine_iterations": _safe_int((latest.get("zero_refine") or {}).get("iterations", 0), 0),
        "latest_refine_final_drift": _safe_float((latest.get("zero_refine") or {}).get("final_drift", 1.0), 1.0),
        "latest_refine_drift_delta": _safe_float((latest.get("zero_refine") or {}).get("drift_delta", 0.0), 0.0),
        "avg_plan_score": statistics.mean(plan_scores) if plan_scores else 0.0,
    }


def build_civilization_policy_dashboard(
    history_jsonl: str,
    output_html: str,
    output_json: str = "",
    window_days: int = 7,
) -> Dict[str, Any]:
    rows = _load_jsonl(Path(history_jsonl))
    windows = sorted({7, 30, int(window_days)})
    windows_summary = {str(w): _build_window_summary(rows, w) for w in windows}
    active_key = str(int(window_days))
    active = windows_summary.get(active_key, _build_window_summary(rows, int(window_days)))
    summary = {"window_days": int(window_days), "windows": windows_summary, **active}

    data_json = json.dumps(windows_summary, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Civilization Policy Dashboard v0.1</title>
  <style>
    body {{ font-family: "Segoe UI", "Yu Gothic UI", sans-serif; background:#f7f8fb; margin:0; padding:16px; }}
    .card {{ background:#fff; border:1px solid #d9dce5; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .toolbar {{ display:flex; gap:8px; margin-bottom:8px; }}
    .btn {{ border:1px solid #cfd5e3; background:#fff; border-radius:8px; padding:6px 10px; cursor:pointer; }}
    .btn.active {{ background:#1f5b8f; color:#fff; border-color:#1f5b8f; }}
    .kpi {{ display:grid; grid-template-columns: repeat(4, minmax(160px, 1fr)); gap:10px; }}
    .item {{ background:#f3f6fc; border:1px solid #d6deef; border-radius:8px; padding:10px; }}
    canvas {{ width:100%; max-width:1100px; height:170px; border:1px solid #e5e7eb; border-radius:8px; background:#fff; margin-bottom:8px; }}
    table {{ width:100%; border-collapse: collapse; font-size:12px; }}
    th, td {{ border-bottom:1px solid #e5e7eb; text-align:left; padding:6px; }}
    th {{ background:#eef2ff; }}
    .safe {{ background:#fff7f7; }}
  </style>
</head>
<body>
  <div class="card">
    <h3>Civilization Policy Timeline (Day2.5 v0.1)</h3>
    <div class="toolbar">
      <button id="window-7" class="btn">7d</button>
      <button id="window-30" class="btn">30d</button>
    </div>
    <div id="headline">window_days: {summary["window_days"]} / sample_count: {summary["sample_count"]}</div>
  </div>
  <div class="card kpi">
    <div class="item"><b>latest_plan_mode</b><div id="kpi-mode">{summary["latest_plan_mode"]}</div></div>
    <div class="item"><b>avg_plan_score</b><div id="kpi-score">{summary["avg_plan_score"]:.4f}</div></div>
    <div class="item"><b>safe_mode_count</b><div id="kpi-safe">{summary["safe_mode_count"]}</div></div>
    <div class="item"><b>samples</b><div id="kpi-count">{summary["sample_count"]}</div></div>
  </div>
  <div class="card kpi">
    <div class="item"><b>refine_iterations(latest)</b><div id="kpi-ref-it">{summary["latest_refine_iterations"]}</div></div>
    <div class="item"><b>refine_final_drift</b><div id="kpi-ref-drift">{summary["latest_refine_final_drift"]:.4f}</div></div>
    <div class="item"><b>refine_drift_delta</b><div id="kpi-ref-delta">{summary["latest_refine_drift_delta"]:.4f}</div></div>
    <div class="item"><b>trace</b><div>ZeroInference Refinement v1.0</div></div>
  </div>
  <div class="card">
    <h4>Policy Charts</h4>
    <canvas id="chart-plan-mode" width="1100" height="170"></canvas>
    <canvas id="chart-plan-score" width="1100" height="170"></canvas>
    <canvas id="chart-trend" width="1100" height="170"></canvas>
    <canvas id="chart-refinement" width="1100" height="170"></canvas>
  </div>
  <div class="card">
    <h4>Timeline Table</h4>
    <table>
      <tr><th>cycle</th><th>date</th><th>mode</th><th>score</th><th>trend(c/f/d)</th><th>safe</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawPlanModeTimeline(tl) {{
      const canvas = document.getElementById("chart-plan-mode");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const bw = Math.max(8, w / tl.length - 2);
      tl.forEach((row, i) => {{
        const x = pad + i * (w / tl.length);
        const bh = (Math.max(1, Number(row.plan_value || 1)) / 5.0) * h;
        const y = pad + h - bh;
        ctx.fillStyle = row.plan_color || "#64748b";
        ctx.fillRect(x, y, bw, bh);
        if (row.safe_mode) {{
          ctx.fillStyle = "rgba(220,38,38,0.2)";
          ctx.fillRect(x, pad, bw, h);
        }}
      }});
    }}

    function drawPlanScoreChart(tl) {{
      const canvas = document.getElementById("chart-plan-score");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const values = tl.map(x => Number(x.plan_score || 0));
      const vars = tl.map(x => Number((x.variance||{{}}).c_index_var || 0));
      const minV = Math.min(...values, -1);
      const maxV = Math.max(...values, 1);
      const scale = (v) => {{
        if (maxV === minV) return pad + h / 2;
        return pad + h - ((v - minV) / (maxV - minV)) * h;
      }};
      ctx.fillStyle = "rgba(124,58,237,0.12)";
      vars.forEach((v, i) => {{
        const x = pad + (values.length === 1 ? 0 : (w * i / (values.length - 1)));
        const bh = Math.min(h, Math.max(1, v * h));
        ctx.fillRect(x - 3, pad + h - bh, 6, bh);
      }});
      ctx.strokeStyle = "#2563eb";
      ctx.lineWidth = 2;
      ctx.beginPath();
      values.forEach((v, i) => {{
        const x = pad + (values.length === 1 ? 0 : (w * i / (values.length - 1)));
        const y = scale(v);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();
    }}

    function drawTrendTimeline(tl) {{
      const canvas = document.getElementById("chart-trend");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const rows = ["c_index", "fallback", "dropped"];
      ctx.font = "16px Segoe UI";
      rows.forEach((key, rowIdx) => {{
        const y = pad + 30 + rowIdx * 45;
        ctx.fillStyle = "#334155";
        ctx.fillText(key, 6, y);
        tl.forEach((r, i) => {{
          const x = pad + (tl.length === 1 ? 0 : (w * i / (tl.length - 1)));
          const sym = (((r.trend_symbols||{{}})[key]) || "·");
          ctx.fillStyle = "#0f172a";
          ctx.fillText(sym, x, y);
        }});
      }});
    }}

    function drawRefinementChart(tl) {{
      const canvas = document.getElementById("chart-refinement");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const finalDrift = tl.map(x => Number(((x.zero_refine||{{}}).final_drift) || 0));
      const delta = tl.map(x => Number(((x.zero_refine||{{}}).drift_delta) || 0));
      const iterations = tl.map(x => Number(((x.zero_refine||{{}}).iterations) || 0));
      const maxIter = Math.max(...iterations, 1);
      const minV = Math.min(...finalDrift, ...delta, 0);
      const maxV = Math.max(...finalDrift, ...delta, 1);
      const sx = (i) => pad + (tl.length === 1 ? 0 : (w * i / (tl.length - 1)));
      const sy = (v) => maxV === minV ? (pad + h / 2) : (pad + h - ((v - minV) / (maxV - minV)) * h);

      // iterations (bar)
      iterations.forEach((v, i) => {{
        const x = sx(i);
        const bh = (v / maxIter) * (h * 0.35);
        ctx.fillStyle = "rgba(30,64,175,0.16)";
        ctx.fillRect(x - 3, pad + h - bh, 6, bh);
      }});

      // final drift
      ctx.strokeStyle = "#dc2626";
      ctx.lineWidth = 2;
      ctx.beginPath();
      finalDrift.forEach((v, i) => {{
        const x = sx(i), y = sy(v);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();

      // drift delta
      ctx.strokeStyle = "#16a34a";
      ctx.lineWidth = 2;
      ctx.beginPath();
      delta.forEach((v, i) => {{
        const x = sx(i), y = sy(v);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();
    }}

    function render(windowKey) {{
      const s = DATA[windowKey];
      if (!s) return;
      active = windowKey;
      const tl = s.timeline || [];
      document.getElementById("headline").textContent = `window_days: ${{s.window_days}} / sample_count: ${{s.sample_count}}`;
      document.getElementById("kpi-mode").textContent = s.latest_plan_mode || "normal";
      document.getElementById("kpi-score").textContent = Number(s.avg_plan_score || 0).toFixed(4);
      document.getElementById("kpi-safe").textContent = Number(s.safe_mode_count || 0);
      document.getElementById("kpi-count").textContent = Number(s.sample_count || 0);
      document.getElementById("kpi-ref-it").textContent = Number(s.latest_refine_iterations || 0);
      document.getElementById("kpi-ref-drift").textContent = Number(s.latest_refine_final_drift || 0).toFixed(4);
      document.getElementById("kpi-ref-delta").textContent = Number(s.latest_refine_drift_delta || 0).toFixed(4);
      drawPlanModeTimeline(tl);
      drawPlanScoreChart(tl);
      drawTrendTimeline(tl);
      drawRefinementChart(tl);

      const body = document.getElementById("table-body");
      body.innerHTML = "";
      tl.forEach((r) => {{
        const tr = document.createElement("tr");
        if (r.safe_mode) tr.classList.add("safe");
        const trend = `${{((r.trend_symbols||{{}}).c_index||"·")}} / ${{((r.trend_symbols||{{}}).fallback||"·")}} / ${{((r.trend_symbols||{{}}).dropped||"·")}}`;
        tr.innerHTML = `<td>${{r.cycle_id}}</td><td>${{String(r.timestamp||"").slice(0,10)}}</td><td>${{r.plan_mode}}</td><td>${{Number(r.plan_score||0).toFixed(4)}}</td><td>${{trend}}</td><td>${{r.safe_mode ? "true" : "false"}}</td>`;
        body.appendChild(tr);
      }});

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
    print(f"civilization_policy_dashboard={out_html}")
    if output_json:
        print(f"civilization_policy_summary={output_json}")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Build civilization policy timeline dashboard (Day2.5)")
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", default="")
    parser.add_argument("--window-days", type=int, default=7)
    args = parser.parse_args()
    build_civilization_policy_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
