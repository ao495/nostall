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


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    timeline: List[Dict[str, Any]] = []
    for row in recent:
        mp = row.get("meta_policy", {}) if isinstance(row.get("meta_policy"), dict) else {}
        weights = mp.get("meta_policy", {}) if isinstance(mp.get("meta_policy"), dict) else {}
        signals = mp.get("signals", {}) if isinstance(mp.get("signals"), dict) else {}
        timeline.append(
            {
                "cycle_id": _safe_int(row.get("cycle_id", 0), 0),
                "timestamp": str(row.get("timestamp", "")),
                "exploration_weight": _safe_float(weights.get("exploration_weight", 0.5), 0.5),
                "stability_weight": _safe_float(weights.get("stability_weight", 0.5), 0.5),
                "risk_weight": _safe_float(weights.get("risk_weight", 0.5), 0.5),
                "consolidation_weight": _safe_float(weights.get("consolidation_weight", 0.5), 0.5),
                "signals": {
                    "exploration_bias": _safe_float(signals.get("exploration_bias", 0.0), 0.0),
                    "stability_bias": _safe_float(signals.get("stability_bias", 0.0), 0.0),
                    "policy_volatility": _safe_float(signals.get("policy_volatility", 0.0), 0.0),
                    "correction_frequency": _safe_float(signals.get("correction_frequency", 0.0), 0.0),
                },
                "meta_policy_reason": mp.get("meta_policy_reason", [])
                if isinstance(mp.get("meta_policy_reason"), list)
                else [],
            }
        )

    labels = [str(x.get("timestamp", ""))[:10] for x in timeline]
    ew = [_safe_float(x.get("exploration_weight", 0.5), 0.5) for x in timeline]
    sw = [_safe_float(x.get("stability_weight", 0.5), 0.5) for x in timeline]
    rw = [_safe_float(x.get("risk_weight", 0.5), 0.5) for x in timeline]
    cw = [_safe_float(x.get("consolidation_weight", 0.5), 0.5) for x in timeline]

    s_eb = [_safe_float((x.get("signals") or {}).get("exploration_bias", 0.0), 0.0) for x in timeline]
    s_sb = [_safe_float((x.get("signals") or {}).get("stability_bias", 0.0), 0.0) for x in timeline]
    s_pv = [_safe_float((x.get("signals") or {}).get("policy_volatility", 0.0), 0.0) for x in timeline]
    s_cf = [_safe_float((x.get("signals") or {}).get("correction_frequency", 0.0), 0.0) for x in timeline]
    latest = timeline[-1] if timeline else {}

    return {
        "window_days": int(window_days),
        "sample_count": len(timeline),
        "timeline": timeline,
        "labels": labels,
        "weights": {
            "exploration_weight": ew,
            "stability_weight": sw,
            "risk_weight": rw,
            "consolidation_weight": cw,
        },
        "signals": {
            "exploration_bias": s_eb,
            "stability_bias": s_sb,
            "policy_volatility": s_pv,
            "correction_frequency": s_cf,
        },
        "latest_weights": {
            "exploration_weight": _safe_float(latest.get("exploration_weight", 0.5), 0.5),
            "stability_weight": _safe_float(latest.get("stability_weight", 0.5), 0.5),
            "risk_weight": _safe_float(latest.get("risk_weight", 0.5), 0.5),
            "consolidation_weight": _safe_float(latest.get("consolidation_weight", 0.5), 0.5),
        },
        "avg_exploration_weight": statistics.mean(ew) if ew else 0.0,
        "avg_stability_weight": statistics.mean(sw) if sw else 0.0,
    }


def build_civilization_meta_policy_dashboard(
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
  <title>Civilization Meta-Policy Dashboard v0.1</title>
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
  </style>
</head>
<body>
  <div class="card">
    <h3>Civilization Meta-Policy Timeline (Day5.5 v0.1)</h3>
    <div class="toolbar">
      <button id="window-7" class="btn">7d</button>
      <button id="window-30" class="btn">30d</button>
    </div>
    <div id="headline">window_days: {summary["window_days"]} / sample_count: {summary["sample_count"]}</div>
  </div>
  <div class="card kpi">
    <div class="item"><b>avg_exploration_weight</b><div id="kpi-ew">{summary["avg_exploration_weight"]:.4f}</div></div>
    <div class="item"><b>avg_stability_weight</b><div id="kpi-sw">{summary["avg_stability_weight"]:.4f}</div></div>
    <div class="item"><b>latest_risk_weight</b><div id="kpi-rw">{summary["latest_weights"]["risk_weight"]:.4f}</div></div>
    <div class="item"><b>samples</b><div id="kpi-count">{summary["sample_count"]}</div></div>
  </div>
  <div class="card">
    <h4>Meta-Policy Charts</h4>
    <canvas id="chart-meta-weights" width="1100" height="170"></canvas>
    <canvas id="chart-meta-signals" width="1100" height="170"></canvas>
  </div>
  <div class="card">
    <h4>Meta-Policy Reason Log</h4>
    <table>
      <tr><th>cycle</th><th>date</th><th>weights (e/s/r/c)</th><th>reasons</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <script>
    const DATA = {data_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawMultiLine(canvasId, seriesMap, colors) {{
      const canvas = document.getElementById(canvasId);
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const keys = Object.keys(seriesMap || {{}});
      if (!keys.length) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const all = [];
      keys.forEach((k) => (seriesMap[k] || []).forEach((v) => all.push(Number(v || 0))));
      if (!all.length) return;
      const minV = Math.min(...all, 0);
      const maxV = Math.max(...all, 1);
      const scale = (v) => {{
        if (maxV === minV) return pad + h / 2;
        return pad + h - ((v - minV) / (maxV - minV)) * h;
      }};
      keys.forEach((k, idx) => {{
        const arr = seriesMap[k] || [];
        ctx.strokeStyle = colors[idx % colors.length];
        ctx.lineWidth = 2;
        ctx.beginPath();
        arr.forEach((v, i) => {{
          const x = pad + (arr.length <= 1 ? 0 : (w * i / (arr.length - 1)));
          const y = scale(Number(v || 0));
          if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }});
        ctx.stroke();
      }});
    }}

    function render(windowKey) {{
      const s = DATA[windowKey];
      if (!s) return;
      active = windowKey;
      document.getElementById("headline").textContent = `window_days: ${{s.window_days}} / sample_count: ${{s.sample_count}}`;
      document.getElementById("kpi-ew").textContent = Number(s.avg_exploration_weight || 0).toFixed(4);
      document.getElementById("kpi-sw").textContent = Number(s.avg_stability_weight || 0).toFixed(4);
      document.getElementById("kpi-rw").textContent = Number((s.latest_weights || {{}}).risk_weight || 0).toFixed(4);
      document.getElementById("kpi-count").textContent = Number(s.sample_count || 0);

      drawMultiLine(
        "chart-meta-weights",
        s.weights || {{}},
        ["#2563eb", "#16a34a", "#dc2626", "#7c3aed"]
      );
      drawMultiLine(
        "chart-meta-signals",
        s.signals || {{}},
        ["#0f172a", "#f59e0b", "#ec4899", "#0891b2"]
      );

      const body = document.getElementById("table-body");
      body.innerHTML = "";
      (s.timeline || []).forEach((r) => {{
        const tr = document.createElement("tr");
        const reasons = (r.meta_policy_reason || []).join(", ");
        tr.innerHTML =
          `<td>${{r.cycle_id}}</td>` +
          `<td>${{String(r.timestamp || "").slice(0,10)}}</td>` +
          `<td>${{Number(r.exploration_weight || 0).toFixed(3)}} / ${{Number(r.stability_weight || 0).toFixed(3)}} / ${{Number(r.risk_weight || 0).toFixed(3)}} / ${{Number(r.consolidation_weight || 0).toFixed(3)}}</td>` +
          `<td>${{reasons}}</td>`;
        body.appendChild(tr);
      }});

      document.querySelectorAll(".btn").forEach((b) => b.classList.remove("active"));
      const activeBtn = document.getElementById("window-" + windowKey);
      if (activeBtn) activeBtn.classList.add("active");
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
    parser = argparse.ArgumentParser(description="Build civilization meta-policy dashboard v0.1")
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", default="")
    parser.add_argument("--window-days", type=int, default=7)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    summary = build_civilization_meta_policy_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    print(f"civilization_meta_policy_dashboard={args.output_html}")
    if args.output_json:
        print(f"civilization_meta_policy_summary={args.output_json}")
    print(
        f"civilization_meta_policy_latest_risk_weight="
        f"{_safe_float((summary.get('latest_weights') or {}).get('risk_weight', 0.0), 0.0):.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
