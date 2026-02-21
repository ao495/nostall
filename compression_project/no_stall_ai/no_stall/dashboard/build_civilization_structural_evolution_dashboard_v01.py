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


def structural_mode_color(mode: str) -> str:
    table = {
        "expand_views": "#2563eb",
        "rewire": "#7c3aed",
        "rebuild": "#dc2626",
        "micro_tune": "#16a34a",
        "hold": "#f59e0b",
    }
    return table.get(str(mode), "#64748b")


def _sum_modifiers(modifiers: Dict[str, Any]) -> int:
    total = 0
    for value in modifiers.values():
        if isinstance(value, bool):
            total += 1 if value else 0
        elif isinstance(value, (int, float)):
            total += 1 if float(value) > 0 else 0
    return total


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    timeline: List[Dict[str, Any]] = []
    fitness_series: List[float] = []
    coherence_series: List[float] = []
    drift_resilience_series: List[float] = []
    modifier_activity: Dict[str, int] = {}

    for row in recent:
        structural = row.get("structural_evolution", {})
        if not isinstance(structural, dict):
            continue
        signals = structural.get("signals", {})
        if not isinstance(signals, dict):
            signals = {}
        modifiers = structural.get("modifiers", {})
        if not isinstance(modifiers, dict):
            modifiers = {}

        for key, value in modifiers.items():
            if isinstance(value, bool) and value:
                modifier_activity[key] = modifier_activity.get(key, 0) + 1
            elif isinstance(value, (int, float)) and float(value) > 0:
                modifier_activity[key] = modifier_activity.get(key, 0) + 1

        fitness = _safe_float(structural.get("fitness_score", 0.0), 0.0)
        coherence = _safe_float(signals.get("view_utilization", 0.0), 0.0)
        drift_resilience = _safe_float(signals.get("correction_resilience", 0.0), 0.0)

        fitness_series.append(fitness)
        coherence_series.append(coherence)
        drift_resilience_series.append(drift_resilience)

        timeline.append(
            {
                "cycle_id": _safe_int(row.get("cycle_id", 0), 0),
                "timestamp": str(row.get("timestamp", "")),
                "mode": str(structural.get("mode", "micro_tune")),
                "mode_color": structural_mode_color(str(structural.get("mode", "micro_tune"))),
                "fitness": fitness,
                "modifiers": modifiers,
                "modifier_count": _sum_modifiers(modifiers),
                "signals": {
                    "coherence": coherence,
                    "drift_resilience": drift_resilience,
                    "fuse_efficiency": _safe_float(signals.get("fuse_efficiency", 0.0), 0.0),
                    "policy_alignment": _safe_float(signals.get("policy_alignment", 0.0), 0.0),
                    "volatility": _safe_float(signals.get("volatility", 0.0), 0.0),
                },
                "reason": structural.get("reason", [])
                if isinstance(structural.get("reason"), list)
                else [],
            }
        )

    labels = [str(x.get("timestamp", ""))[:10] for x in timeline]
    latest = timeline[-1] if timeline else {}
    return {
        "window_days": int(window_days),
        "sample_count": len(timeline),
        "timeline": timeline,
        "labels": labels,
        "fitness_series": fitness_series,
        "coherence_series": coherence_series,
        "drift_resilience_series": drift_resilience_series,
        "avg_fitness": statistics.mean(fitness_series) if fitness_series else 0.0,
        "latest_mode": str(latest.get("mode", "micro_tune")),
        "modifier_activity": modifier_activity,
    }


def build_civilization_structural_evolution_dashboard(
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
  <title>Civilization Structural Evolution Dashboard v0.1</title>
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
    .chip {{ display:inline-block; border:1px solid #d1d5db; border-radius:999px; padding:2px 8px; margin-right:4px; background:#f8fafc; }}
  </style>
</head>
<body>
  <div class="card">
    <h3>Civilization Structural Evolution Timeline (Day6.5 v0.1)</h3>
    <div class="toolbar">
      <button id="window-7" class="btn">7d</button>
      <button id="window-30" class="btn">30d</button>
    </div>
    <div id="headline">window_days: {summary["window_days"]} / sample_count: {summary["sample_count"]}</div>
  </div>
  <div class="card kpi">
    <div class="item"><b>latest_mode</b><div id="kpi-mode">{summary["latest_mode"]}</div></div>
    <div class="item"><b>avg_fitness</b><div id="kpi-fit">{summary["avg_fitness"]:.4f}</div></div>
    <div class="item"><b>samples</b><div id="kpi-count">{summary["sample_count"]}</div></div>
    <div class="item"><b>modifier_types</b><div id="kpi-mod">{len(summary.get("modifier_activity", {}))}</div></div>
  </div>
  <div class="card">
    <h4>Structural Evolution Charts</h4>
    <canvas id="chart-structural-mode" width="1100" height="170"></canvas>
    <canvas id="chart-structural-fitness" width="1100" height="170"></canvas>
    <canvas id="chart-structural-modifiers" width="1100" height="170"></canvas>
  </div>
  <div class="card">
    <h4>Modifier Activity</h4>
    <div id="modifier-activity"></div>
  </div>
  <div class="card">
    <h4>Timeline Table</h4>
    <table>
      <tr><th>cycle</th><th>date</th><th>mode</th><th>fitness</th><th>signals</th><th>reason</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawStructuralModeTimeline(tl) {{
      const canvas = document.getElementById("chart-structural-mode");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const bw = Math.max(8, w / tl.length - 2);
      tl.forEach((row, i) => {{
        const x = pad + i * (w / tl.length);
        const y = pad + h * 0.15;
        const bh = h * 0.7;
        ctx.fillStyle = row.mode_color || "#64748b";
        ctx.fillRect(x, y, bw, bh);
      }});
    }}

    function drawStructuralFitnessChart(tl) {{
      const canvas = document.getElementById("chart-structural-fitness");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const fit = tl.map(x => Number(x.fitness || 0));
      const coh = tl.map(x => Number((x.signals||{{}}).coherence || 0));
      const dr = tl.map(x => Number((x.signals||{{}}).drift_resilience || 0));
      const maxV = Math.max(1, ...fit, ...coh, ...dr);
      const minV = Math.min(0, ...fit, ...coh, ...dr);
      const scale = (v) => {{
        if (maxV === minV) return pad + h / 2;
        return pad + h - ((v - minV) / (maxV - minV)) * h;
      }};
      const drawLine = (arr, color) => {{
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.beginPath();
        arr.forEach((v, i) => {{
          const x = pad + (arr.length === 1 ? 0 : (w * i / (arr.length - 1)));
          const y = scale(v);
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }});
        ctx.stroke();
      }};
      drawLine(fit, "#2563eb");
      drawLine(coh, "#16a34a");
      drawLine(dr, "#7c3aed");
    }}

    function drawModifierHeat(tl) {{
      const canvas = document.getElementById("chart-structural-modifiers");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const vals = tl.map(x => Number(x.modifier_count || 0));
      const maxV = Math.max(1, ...vals);
      const bw = Math.max(8, w / tl.length - 2);
      vals.forEach((v, i) => {{
        const x = pad + i * (w / tl.length);
        const alpha = 0.1 + 0.8 * (v / maxV);
        ctx.fillStyle = `rgba(124,58,237,${{alpha}})`;
        ctx.fillRect(x, pad, bw, h);
      }});
    }}

    function renderModifierActivity(obj) {{
      const root = document.getElementById("modifier-activity");
      root.innerHTML = "";
      const entries = Object.entries(obj || {{}}).sort((a,b) => b[1]-a[1]);
      if (entries.length === 0) {{
        root.textContent = "modifier activity: none";
        return;
      }}
      entries.forEach(([k,v]) => {{
        const span = document.createElement("span");
        span.className = "chip";
        span.textContent = `${{k}}: ${{v}}`;
        root.appendChild(span);
      }});
    }}

    function render(windowKey) {{
      const s = DATA[windowKey];
      if (!s) return;
      active = windowKey;
      const tl = s.timeline || [];
      document.getElementById("headline").textContent = `window_days: ${{s.window_days}} / sample_count: ${{s.sample_count}}`;
      document.getElementById("kpi-mode").textContent = String(s.latest_mode || "micro_tune");
      document.getElementById("kpi-fit").textContent = Number(s.avg_fitness || 0).toFixed(4);
      document.getElementById("kpi-count").textContent = Number(s.sample_count || 0);
      document.getElementById("kpi-mod").textContent = Object.keys(s.modifier_activity || {{}}).length;

      drawStructuralModeTimeline(tl);
      drawStructuralFitnessChart(tl);
      drawModifierHeat(tl);
      renderModifierActivity(s.modifier_activity || {{}});

      const body = document.getElementById("table-body");
      body.innerHTML = "";
      tl.forEach((r) => {{
        const tr = document.createElement("tr");
        const sig = r.signals || {{}};
        const reason = (r.reason || []).join(", ");
        tr.innerHTML = `<td>${{r.cycle_id}}</td><td>${{String(r.timestamp||"").slice(0,10)}}</td><td>${{r.mode}}</td><td>${{Number(r.fitness||0).toFixed(4)}}</td><td>coh=${{Number(sig.coherence||0).toFixed(3)}} / dr=${{Number(sig.drift_resilience||0).toFixed(3)}} / vol=${{Number(sig.volatility||0).toFixed(3)}}</td><td>${{reason}}</td>`;
        body.appendChild(tr);
      }});

      document.getElementById("window-7")?.classList.toggle("active", windowKey === "7");
      document.getElementById("window-30")?.classList.toggle("active", windowKey === "30");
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

    return summary


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build civilization structural evolution dashboard v0.1")
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", default="")
    parser.add_argument("--window-days", type=int, default=7)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    summary = build_civilization_structural_evolution_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    print(f"civilization_structural_evolution_dashboard={args.output_html}")
    if args.output_json:
        print(f"civilization_structural_evolution_summary={args.output_json}")
    print(f"civilization_structural_evolution_latest_mode={summary.get('latest_mode', 'micro_tune')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
