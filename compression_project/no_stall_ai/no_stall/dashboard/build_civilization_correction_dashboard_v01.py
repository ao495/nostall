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


def compute_effect_score(pre: Dict[str, float], post: Dict[str, float]) -> float:
    c_gain = _safe_float(post.get("c_index", 0.0), 0.0) - _safe_float(pre.get("c_index", 0.0), 0.0)
    f_delta = _safe_float(post.get("fallback_rate", 0.0), 0.0) - _safe_float(pre.get("fallback_rate", 0.0), 0.0)
    v_delta = _safe_float(post.get("variance", 0.0), 0.0) - _safe_float(pre.get("variance", 0.0), 0.0)
    # Higher c_index and lower fallback/variance are treated as better recovery.
    return round(c_gain - 0.5 * f_delta - 0.25 * v_delta, 6)


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    timeline: List[Dict[str, Any]] = []
    for row in recent:
        correction = row.get("correction", {}) if isinstance(row.get("correction"), dict) else {}
        reinforce = row.get("reinforce", {}) if isinstance(row.get("reinforce"), dict) else {}
        variance = row.get("variance", {}) if isinstance(row.get("variance"), dict) else {}
        effect = correction.get("effect", {}) if isinstance(correction.get("effect"), dict) else {}

        pre = {
            "c_index": _safe_float(reinforce.get("latest_global_c_index", 0.0), 0.0),
            "fallback_rate": _safe_float(reinforce.get("fallback_rate", 0.0), 0.0),
            "variance": _safe_float(variance.get("c_index_var", 0.0), 0.0),
        }
        post = {
            "c_index": _safe_float(effect.get("post_cindex", pre["c_index"]), pre["c_index"]),
            "fallback_rate": _safe_float(effect.get("post_fallback", pre["fallback_rate"]), pre["fallback_rate"]),
            "variance": _safe_float(effect.get("post_variance", pre["variance"]), pre["variance"]),
        }
        effect_score = compute_effect_score(pre, post)
        entry = {
            "cycle_id": _safe_int(row.get("cycle_id", 0), 0),
            "timestamp": str(row.get("timestamp", "")),
            "correction_triggered": _safe_bool(correction.get("triggered", False)),
            "trigger_reason": correction.get("trigger_reason", []) if isinstance(correction.get("trigger_reason"), list) else [],
            "actions": correction.get("actions", []) if isinstance(correction.get("actions"), list) else [],
            "pre": pre,
            "post": post,
            "effect_score": effect_score,
            "safe_mode": _safe_bool(row.get("safe_mode", False)),
        }
        timeline.append(entry)

    labels = [str(x.get("timestamp", ""))[:10] for x in timeline]
    triggered_series = [1 if _safe_bool(x.get("correction_triggered", False)) else 0 for x in timeline]
    pre_c_index = [_safe_float((x.get("pre") or {}).get("c_index", 0.0), 0.0) for x in timeline]
    post_c_index = [_safe_float((x.get("post") or {}).get("c_index", 0.0), 0.0) for x in timeline]
    effect_scores = [_safe_float(x.get("effect_score", 0.0), 0.0) for x in timeline]
    triggered_count = sum(triggered_series)
    latest = timeline[-1] if timeline else {}
    return {
        "window_days": window_days,
        "sample_count": len(timeline),
        "triggered_count": triggered_count,
        "timeline": timeline,
        "labels": labels,
        "triggered_series": triggered_series,
        "pre_c_index_series": pre_c_index,
        "post_c_index_series": post_c_index,
        "effect_score_series": effect_scores,
        "avg_effect_score": statistics.mean(effect_scores) if effect_scores else 0.0,
        "latest_triggered": _safe_bool(latest.get("correction_triggered", False)),
    }


def build_civilization_correction_dashboard(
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
  <title>Civilization Correction Dashboard v0.1</title>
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
    .triggered {{ background:#eff6ff; }}
    .safe {{ outline: 2px solid rgba(220,38,38,0.25); }}
  </style>
</head>
<body>
  <div class="card">
    <h3>Civilization Self-Correction Timeline (Day3.5 v0.1)</h3>
    <div class="toolbar">
      <button id="window-7" class="btn">7d</button>
      <button id="window-30" class="btn">30d</button>
    </div>
    <div id="headline">window_days: {summary["window_days"]} / sample_count: {summary["sample_count"]}</div>
  </div>
  <div class="card kpi">
    <div class="item"><b>triggered_count</b><div id="kpi-triggered">{summary["triggered_count"]}</div></div>
    <div class="item"><b>avg_effect_score</b><div id="kpi-effect">{summary["avg_effect_score"]:.4f}</div></div>
    <div class="item"><b>latest_triggered</b><div id="kpi-latest">{str(summary["latest_triggered"]).lower()}</div></div>
    <div class="item"><b>samples</b><div id="kpi-count">{summary["sample_count"]}</div></div>
  </div>
  <div class="card">
    <h4>Correction Charts</h4>
    <canvas id="chart-trigger" width="1100" height="170"></canvas>
    <canvas id="chart-recovery" width="1100" height="170"></canvas>
    <canvas id="chart-effect" width="1100" height="170"></canvas>
  </div>
  <div class="card">
    <h4>Correction Timeline Table</h4>
    <table>
      <tr><th>cycle</th><th>date</th><th>triggered</th><th>reason</th><th>actions</th><th>effect_score</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawTriggerTimeline(tl) {{
      const canvas = document.getElementById("chart-trigger");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const bw = Math.max(8, w / tl.length - 2);
      tl.forEach((row, i) => {{
        const x = pad + i * (w / tl.length);
        const triggered = !!row.correction_triggered;
        const bh = triggered ? h * 0.9 : h * 0.2;
        const y = pad + h - bh;
        ctx.fillStyle = triggered ? "#2563eb" : "#cbd5e1";
        ctx.fillRect(x, y, bw, bh);
        if (row.safe_mode) {{
          ctx.fillStyle = "rgba(220,38,38,0.2)";
          ctx.fillRect(x, pad, bw, h);
        }}
      }});
    }}

    function drawRecoveryChart(tl) {{
      const canvas = document.getElementById("chart-recovery");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const pre = tl.map(x => Number((x.pre||{{}}).c_index || 0));
      const post = tl.map(x => Number((x.post||{{}}).c_index || 0));
      const minV = Math.min(...pre, ...post, 0);
      const maxV = Math.max(...pre, ...post, 1);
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
      drawLine(pre, "#64748b");
      drawLine(post, "#16a34a");
    }}

    function drawEffectScoreChart(tl) {{
      const canvas = document.getElementById("chart-effect");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const vals = tl.map(x => Number(x.effect_score || 0));
      const minV = Math.min(...vals, -0.5);
      const maxV = Math.max(...vals, 0.5);
      const scale = (v) => {{
        if (maxV === minV) return pad + h / 2;
        return pad + h - ((v - minV) / (maxV - minV)) * h;
      }};
      // zero line
      const y0 = scale(0);
      ctx.strokeStyle = "#94a3b8";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pad, y0);
      ctx.lineTo(pad + w, y0);
      ctx.stroke();
      vals.forEach((v, i) => {{
        const x = pad + (vals.length === 1 ? 0 : (w * i / (vals.length - 1)));
        const y = scale(v);
        ctx.fillStyle = v >= 0 ? "#2563eb" : "#dc2626";
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fill();
      }});
      ctx.strokeStyle = "#1f2937";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      vals.forEach((v, i) => {{
        const x = pad + (vals.length === 1 ? 0 : (w * i / (vals.length - 1)));
        const y = scale(v);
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
      document.getElementById("kpi-triggered").textContent = Number(s.triggered_count || 0);
      document.getElementById("kpi-effect").textContent = Number(s.avg_effect_score || 0).toFixed(4);
      document.getElementById("kpi-latest").textContent = String(!!s.latest_triggered);
      document.getElementById("kpi-count").textContent = Number(s.sample_count || 0);

      drawTriggerTimeline(tl);
      drawRecoveryChart(tl);
      drawEffectScoreChart(tl);

      const body = document.getElementById("table-body");
      body.innerHTML = "";
      tl.forEach((r) => {{
        const tr = document.createElement("tr");
        if (r.correction_triggered) tr.classList.add("triggered");
        if (r.safe_mode) tr.classList.add("safe");
        const reasons = (r.trigger_reason || []).join(", ");
        const acts = (r.actions || []).join(", ");
        tr.innerHTML = `<td>${{r.cycle_id}}</td><td>${{String(r.timestamp||"").slice(0,10)}}</td><td>${{r.correction_triggered ? "true" : "false"}}</td><td>${{reasons}}</td><td>${{acts}}</td><td>${{Number(r.effect_score||0).toFixed(4)}}</td>`;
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
    print(f"civilization_correction_dashboard={out_html}")
    if output_json:
        print(f"civilization_correction_summary={output_json}")
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Build civilization correction timeline dashboard (Day3.5)")
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", default="")
    parser.add_argument("--window-days", type=int, default=7)
    args = parser.parse_args()
    build_civilization_correction_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
