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


def knowledge_mode_color(mode: str) -> str:
    table = {
        "refine_concepts": "#2563eb",
        "expand_concepts": "#16a34a",
        "repair_knowledge": "#dc2626",
        "consolidate_knowledge": "#7c3aed",
        "hold_knowledge": "#f59e0b",
    }
    return table.get(str(mode), "#64748b")


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    timeline: List[Dict[str, Any]] = []
    fitness_series: List[float] = []
    coherence_series: List[float] = []
    redundancy_series: List[float] = []
    novelty_series: List[float] = []
    mutation_type_count: Dict[str, int] = {}

    for row in recent:
        ke = row.get("knowledge_evolution", {})
        if not isinstance(ke, dict):
            continue
        signals = ke.get("signals", {})
        if not isinstance(signals, dict):
            signals = {}
        mutations = ke.get("mutations", [])
        if not isinstance(mutations, list):
            mutations = []

        for mutation in mutations:
            if not isinstance(mutation, str) or not mutation:
                continue
            mutation_type = mutation.split(":", 1)[0].strip().lower()
            if mutation_type:
                mutation_type_count[mutation_type] = mutation_type_count.get(mutation_type, 0) + 1

        fitness = _safe_float(ke.get("fitness_score", 0.0), 0.0)
        coherence = _safe_float(signals.get("coherence", 0.0), 0.0)
        redundancy = _safe_float(signals.get("redundancy_pressure", 0.0), 0.0)
        novelty = _safe_float(signals.get("novelty_pressure", 0.0), 0.0)

        fitness_series.append(fitness)
        coherence_series.append(coherence)
        redundancy_series.append(redundancy)
        novelty_series.append(novelty)

        timeline.append(
            {
                "cycle_id": _safe_int(row.get("cycle_id", 0), 0),
                "timestamp": str(row.get("timestamp", "")),
                "mode": str(ke.get("mode", "consolidate_knowledge")),
                "mode_color": knowledge_mode_color(str(ke.get("mode", "consolidate_knowledge"))),
                "fitness": fitness,
                "mutations": mutations,
                "signals": {
                    "coherence": coherence,
                    "redundancy": redundancy,
                    "novelty": novelty,
                    "stability": _safe_float(signals.get("stability", 0.0), 0.0),
                    "meta_alignment": _safe_float(signals.get("meta_alignment", 0.0), 0.0),
                },
                "reason": ke.get("reason", []) if isinstance(ke.get("reason"), list) else [],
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
        "redundancy_series": redundancy_series,
        "novelty_series": novelty_series,
        "avg_fitness": statistics.mean(fitness_series) if fitness_series else 0.0,
        "latest_mode": str(latest.get("mode", "consolidate_knowledge")),
        "mutation_type_count": mutation_type_count,
    }


def build_civilization_knowledge_evolution_dashboard(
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
  <title>Civilization Knowledge Evolution Dashboard v0.1</title>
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
    <h3>Civilization Knowledge Evolution Timeline (Day7.5 v0.1)</h3>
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
    <div class="item"><b>mutation_types</b><div id="kpi-mut">{len(summary.get("mutation_type_count", {}))}</div></div>
  </div>
  <div class="card">
    <h4>Knowledge Evolution Charts</h4>
    <canvas id="chart-knowledge-mode" width="1100" height="170"></canvas>
    <canvas id="chart-knowledge-fitness" width="1100" height="170"></canvas>
    <canvas id="chart-knowledge-mutations" width="1100" height="170"></canvas>
  </div>
  <div class="card">
    <h4>Mutation Activity</h4>
    <div id="mutation-activity"></div>
  </div>
  <div class="card">
    <h4>Timeline Table</h4>
    <table>
      <tr><th>cycle</th><th>date</th><th>mode</th><th>fitness</th><th>signals</th><th>mutations</th><th>reason</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawKnowledgeModeTimeline(tl) {{
      const canvas = document.getElementById("chart-knowledge-mode");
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

    function drawKnowledgeFitnessChart(tl) {{
      const canvas = document.getElementById("chart-knowledge-fitness");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const fit = tl.map(x => Number(x.fitness || 0));
      const coh = tl.map(x => Number((x.signals||{{}}).coherence || 0));
      const red = tl.map(x => Number((x.signals||{{}}).redundancy || 0));
      const nov = tl.map(x => Number((x.signals||{{}}).novelty || 0));
      const maxV = Math.max(1, ...fit, ...coh, ...red, ...nov);
      const minV = Math.min(0, ...fit, ...coh, ...red, ...nov);
      const scale = (v) => {{
        if (maxV === minV) return pad + h / 2;
        return pad + h - ((v - minV) / (maxV - minV)) * h;
      }};
      function drawLine(arr, color) {{
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.beginPath();
        arr.forEach((v, i) => {{
          const x = pad + (arr.length <= 1 ? 0 : (w * i / (arr.length - 1)));
          const y = scale(v);
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }});
        ctx.stroke();
      }}
      drawLine(fit, "#2563eb");
      drawLine(coh, "#16a34a");
      drawLine(red, "#dc2626");
      drawLine(nov, "#7c3aed");
    }}

    function drawMutationCountChart(tl) {{
      const canvas = document.getElementById("chart-knowledge-mutations");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const values = tl.map(x => (x.mutations || []).length);
      const maxV = Math.max(1, ...values);
      const bw = Math.max(8, w / values.length - 2);
      values.forEach((v, i) => {{
        const x = pad + i * (w / values.length);
        const bh = (v / maxV) * h;
        const y = pad + (h - bh);
        ctx.fillStyle = "#475569";
        ctx.fillRect(x, y, bw, bh);
      }});
    }}

    function render(windowKey) {{
      const s = DATA[windowKey];
      if (!s) return;
      active = windowKey;
      document.getElementById("headline").textContent = `window_days: ${{s.window_days}} / sample_count: ${{s.sample_count}}`;
      document.getElementById("kpi-mode").textContent = s.latest_mode || "n/a";
      document.getElementById("kpi-fit").textContent = Number(s.avg_fitness || 0).toFixed(4);
      document.getElementById("kpi-count").textContent = Number(s.sample_count || 0);
      document.getElementById("kpi-mut").textContent = Object.keys(s.mutation_type_count || {{}}).length;

      drawKnowledgeModeTimeline(s.timeline || []);
      drawKnowledgeFitnessChart(s.timeline || []);
      drawMutationCountChart(s.timeline || []);

      const mutEl = document.getElementById("mutation-activity");
      mutEl.innerHTML = "";
      const mutationEntries = Object.entries(s.mutation_type_count || {{}});
      if (!mutationEntries.length) {{
        mutEl.textContent = "no mutation activity";
      }} else {{
        mutationEntries.sort((a, b) => Number(b[1]) - Number(a[1])).forEach(([k, v]) => {{
          const span = document.createElement("span");
          span.className = "chip";
          span.textContent = `${{k}}:${{v}}`;
          mutEl.appendChild(span);
        }});
      }}

      const tb = document.getElementById("table-body");
      tb.innerHTML = "";
      (s.timeline || []).forEach((row) => {{
        const tr = document.createElement("tr");
        const sig = row.signals || {{}};
        const sigTxt = `coh=${{Number(sig.coherence || 0).toFixed(3)}} red=${{Number(sig.redundancy || 0).toFixed(3)}} nov=${{Number(sig.novelty || 0).toFixed(3)}}`;
        const mutTxt = Array.isArray(row.mutations) ? row.mutations.join(", ") : "";
        const reasonTxt = Array.isArray(row.reason) ? row.reason.join(", ") : "";
        tr.innerHTML = `<td>${{row.cycle_id}}</td><td>${{String(row.timestamp||'').slice(0,10)}}</td><td>${{row.mode}}</td><td>${{Number(row.fitness||0).toFixed(4)}}</td><td>${{sigTxt}}</td><td>${{mutTxt}}</td><td>${{reasonTxt}}</td>`;
        tb.appendChild(tr);
      }});
    }}

    document.getElementById("window-7").addEventListener("click", () => render("7"));
    document.getElementById("window-30").addEventListener("click", () => render("30"));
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
    parser = argparse.ArgumentParser(description="Build civilization knowledge evolution dashboard v0.1")
    parser.add_argument("--history-jsonl", required=True, help="Path to loop history jsonl")
    parser.add_argument("--output-html", required=True, help="Output html path")
    parser.add_argument("--output-json", default="", help="Output summary json path")
    parser.add_argument("--window-days", type=int, default=7, help="Window days for active view")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    summary = build_civilization_knowledge_evolution_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    print(f"civilization_knowledge_evolution_dashboard={args.output_html}")
    if args.output_json:
        print(f"civilization_knowledge_evolution_summary={args.output_json}")
    print(
        "civilization_knowledge_evolution_latest_mode="
        f"{summary.get('latest_mode', 'consolidate_knowledge')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
