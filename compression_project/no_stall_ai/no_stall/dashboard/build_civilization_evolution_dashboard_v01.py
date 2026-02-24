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


def strategy_to_color(mode: str) -> str:
    table = {
        "expansion": "#2563eb",
        "consolidation": "#16a34a",
        "stabilization": "#f59e0b",
        "reconstruction": "#dc2626",
    }
    return table.get(str(mode), "#64748b")


def strategy_to_value(mode: str) -> int:
    table = {
        "reconstruction": 1,
        "stabilization": 2,
        "consolidation": 3,
        "expansion": 4,
    }
    return table.get(str(mode), 2)


def _correction_frequency(rows: List[Dict[str, Any]]) -> float:
    if not rows:
        return 0.0
    count = 0
    for row in rows:
        correction = row.get("correction", {}) if isinstance(row.get("correction"), dict) else {}
        if bool(correction.get("triggered", False)):
            count += 1
    return count / float(len(rows))


def _build_window_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    recent = _filter_rows_window(rows, window_days)
    timeline: List[Dict[str, Any]] = []
    c_index_series: List[float] = []
    variance_series: List[float] = []
    correction_count = 0

    # load persistent forecast model state (if any)
    try:
      state_path = Path("no_stall/scheduler/drift_forecast_state.json")
      model_state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    except Exception:
      model_state = {}

    for i, row in enumerate(recent):
      reinforce = row.get("reinforce", {}) if isinstance(row.get("reinforce"), dict) else {}
      variance = row.get("variance", {}) if isinstance(row.get("variance"), dict) else {}
      correction = row.get("correction", {}) if isinstance(row.get("correction"), dict) else {}
      plan = row.get("plan", {}) if isinstance(row.get("plan"), dict) else {}
      evolution = row.get("evolution", {}) if isinstance(row.get("evolution"), dict) else {}

      # --- drift_forecast 追加 ---
      signals = row.get("signals", {}) if isinstance(row.get("signals"), dict) else {}
      drift_forecast = signals.get("drift_forecast", {}) if isinstance(signals.get("drift_forecast", {}), dict) else {}

      c_index = _safe_float(reinforce.get("latest_global_c_index", 0.0), 0.0)
      c_var = _safe_float(variance.get("c_index_var", 0.0), 0.0)
      c_index_series.append(c_index)
      variance_series.append(c_var)

      if bool(correction.get("triggered", False)):
        correction_count += 1

      recent_rows_for_freq = recent[: i + 1]
      # compute forecast error and attach model state info
      df_val = drift_forecast.get("forecast_drift") if isinstance(drift_forecast, dict) else None
      try:
        forecast_val = float(df_val) if df_val is not None else None
      except Exception:
        forecast_val = None
      actual_val = _safe_float(row.get("drift_final", 0.0), 0.0)
      forecast_error = None
      if forecast_val is not None:
        forecast_error = round(actual_val - float(forecast_val), 6)

      timeline.append(
        {
          "cycle_id": _safe_int(row.get("cycle_id", 0), 0),
          "timestamp": str(row.get("timestamp", "")),
          "strategy": str(evolution.get("mode", "stabilization")),
          "strategy_color": strategy_to_color(str(evolution.get("mode", "stabilization"))),
          "strategy_value": strategy_to_value(str(evolution.get("mode", "stabilization"))),
          "strategy_score": _safe_float(evolution.get("strategy_score", 0.0), 0.0),
          "long_trend": {
            "c_index": statistics.mean(c_index_series[-5:]) if c_index_series else 0.0,
            "variance": statistics.mean(variance_series[-5:]) if variance_series else 0.0,
          },
          "correction": {
            "triggered": bool(correction.get("triggered", False)),
            "frequency": _correction_frequency(recent_rows_for_freq),
          },
          "policy_mode": str(plan.get("mode", "normal")),
          # --- drift_final / drift_forecast 予測値を追加 ---
          "drift_final": actual_val,
          "drift_forecast": drift_forecast,
          "forecast_error": forecast_error,
          "model_state": {
            "bias_correction": model_state.get("bias_correction"),
            "last_alpha_used": model_state.get("last_alpha_used"),
            "ema_alpha": model_state.get("ema_alpha"),
            "observations": model_state.get("observations"),
          },
          # --- Action Effect Stream: scheduler / heal annotations ---
          "actions": {
            "applied_heal_actions": signals.get("applied_heal_actions") if isinstance(signals.get("applied_heal_actions"), list) else [],
            "applied_schedule_changes": signals.get("applied_schedule_changes") if isinstance(signals.get("applied_schedule_changes"), list) else [],
            "skipped_schedule_changes": signals.get("skipped_schedule_changes") if isinstance(signals.get("skipped_schedule_changes"), list) else [],
          },
        }
      )

    labels = [str(x.get("timestamp", ""))[:10] for x in timeline]
    # build simple action-count series for charting
    action_count_series = [
      len((x.get("actions") or {}).get("applied_heal_actions", []))
      + len((x.get("actions") or {}).get("applied_schedule_changes", []))
      for x in timeline
    ]
    strategy_score_series = [_safe_float(x.get("strategy_score", 0.0), 0.0) for x in timeline]
    long_c_index_series = [_safe_float((x.get("long_trend") or {}).get("c_index", 0.0), 0.0) for x in timeline]
    long_variance_series = [_safe_float((x.get("long_trend") or {}).get("variance", 0.0), 0.0) for x in timeline]
    correction_frequency_series = [
        _safe_float((x.get("correction") or {}).get("frequency", 0.0), 0.0) for x in timeline
    ]
    latest = timeline[-1] if timeline else {}
    # --- drift_forecast summary（最新値）も追加 ---
    drift_forecast_latest = latest.get("drift_forecast", {}) if isinstance(latest.get("drift_forecast", {}), dict) else {}
    model_state_summary = model_state if isinstance(model_state, dict) else {}
    return {
      "window_days": int(window_days),
      "sample_count": len(timeline),
      "timeline": timeline,
      "labels": labels,
      "strategy_score_series": strategy_score_series,
      "long_c_index_series": long_c_index_series,
      "long_variance_series": long_variance_series,
      "correction_frequency_series": correction_frequency_series,
      "latest_strategy": str(latest.get("strategy", "stabilization")),
      "avg_strategy_score": statistics.mean(strategy_score_series) if strategy_score_series else 0.0,
      "avg_correction_frequency": statistics.mean(correction_frequency_series)
      if correction_frequency_series
      else 0.0,
      # --- drift_forecast summary ---
      "drift_forecast": drift_forecast_latest,
      "model_state": model_state_summary,
      "action_count_series": action_count_series,
    }

def _build_correlation_summary(rows: List[Dict[str, Any]], window_days: int) -> Dict[str, Any]:
    """Build a lightweight correlation summary for the dashboard Correlation Explorer.

    Produces per-variable Pearson correlation and simple univariate linear regression
    (slope/intercept) versus `drift_final`. Falls back to pure-Python math when
    numpy is not available. The returned structure is intentionally small and
    defensive for dashboard consumption.
    """
    recent = _filter_rows_window(rows, window_days)

    # helper to extract numeric safely
    def _get(row, *keys, default=None):
        cur = row
        for k in keys:
            if not isinstance(cur, dict):
                return default
            cur = cur.get(k, default)
        return cur

    # assemble vectors
    pts = []
    for row in recent:
        df = _safe_float(_get(row, "signals", "drift_forecast", "forecast_drift",), None)
        actual = _safe_float(row.get("drift_final", None), None)
        if df is None or actual is None:
            continue
        strategy_score = _safe_float(_get(row, "evolution", "strategy_score"), 0.0)
        cindex = _safe_float(_get(row, "long_trend", "c_index"), 0.0)
        variance = _safe_float(_get(row, "long_trend", "variance"), 0.0)
        conf = _safe_float(_get(row, "signals", "drift_forecast", "forecast_confidence"), 0.0)
        is_success = bool(row.get("is_success") or (row.get("outcome") or {}).get("is_success") or (row.get("evolution") or {}).get("is_success"))
        pts.append({
            "forecast": df,
            "actual": actual,
            "strategy_score": strategy_score,
            "c_index": cindex,
            "variance": variance,
            "confidence": conf,
            "is_success": is_success,
        })

    if not pts:
        return {"variables": [], "ranked": [], "count": 0}

    # build arrays
    vars_map = {
        "forecast": [p["forecast"] for p in pts],
        "strategy_score": [p["strategy_score"] for p in pts],
        "c_index": [p["c_index"] for p in pts],
        "variance": [p["variance"] for p in pts],
        "confidence": [p["confidence"] for p in pts],
    }
    y = [p["actual"] for p in pts]

    # try numpy for convenience
    use_numpy = False
    try:
        import numpy as _np

        use_numpy = True
    except Exception:
        _np = None

    def _pearson(x, y):
        if use_numpy:
            if len(x) < 2:
                return 0.0
            try:
                r = float(_np.corrcoef(_np.array(x, dtype=float), _np.array(y, dtype=float))[0, 1])
            except Exception:
                r = 0.0
            return r
        # fallback pure python
        try:
            mx = statistics.mean(x)
            my = statistics.mean(y)
            num = sum((a - mx) * (b - my) for a, b in zip(x, y))
            denx = sum((a - mx) ** 2 for a in x)
            deny = sum((b - my) ** 2 for b in y)
            if denx <= 0 or deny <= 0:
                return 0.0
            return num / (denx ** 0.5) / (deny ** 0.5)
        except Exception:
            return 0.0

    def _linear_regression(x, y):
        # returns (slope, intercept)
        if use_numpy:
            try:
                coeffs = _np.polyfit(_np.array(x, dtype=float), _np.array(y, dtype=float), 1)
                return float(coeffs[0]), float(coeffs[1])
            except Exception:
                return 0.0, statistics.mean(y) if y else 0.0
        try:
            mx = statistics.mean(x)
            my = statistics.mean(y)
            num = sum((a - mx) * (b - my) for a, b in zip(x, y))
            den = sum((a - mx) ** 2 for a in x)
            if den == 0:
                return 0.0, my
            slope = num / den
            intercept = my - slope * mx
            return slope, intercept
        except Exception:
            return 0.0, statistics.mean(y) if y else 0.0

    variables: List[Dict[str, Any]] = []
    for name, xs in vars_map.items():
        if not xs:
            continue
        corr = _pearson(xs, y)
        slope, intercept = _linear_regression(xs, y)
        variables.append({
            "name": name,
            "count": len(xs),
            "pearson": round(float(corr), 6),
            "slope": round(float(slope), 6),
            "intercept": round(float(intercept), 6),
        })

    # rank by absolute Pearson correlation (descending)
    ranked = sorted(variables, key=lambda v: abs(v.get("pearson", 0.0)), reverse=True)

    return {"variables": variables, "ranked": ranked, "count": len(pts)}


def build_civilization_evolution_dashboard(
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

    # enrich active summary with correlation explorer data
    try:
        correlation = _build_correlation_summary(rows, int(window_days))
    except Exception:
        correlation = {}

    # attach correlation into the active window summary so the front-end DATA includes it
    if active_key in windows_summary and isinstance(windows_summary.get(active_key), dict):
      windows_summary[active_key]["correlation"] = correlation
    else:
      windows_summary[active_key] = {**(active if isinstance(active, dict) else {}), "correlation": correlation}

    summary = {"window_days": int(window_days), "windows": windows_summary, **active, "correlation": correlation}

    data_json = json.dumps(windows_summary, ensure_ascii=False)
    html = f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Civilization Evolution Dashboard v0.1</title>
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
    <h3>Civilization Evolution Timeline (Day4.5 v0.1)</h3>
    <div class="toolbar">
      <button id="window-7" class="btn">7d</button>
      <button id="window-30" class="btn">30d</button>
    </div>
    <div id="headline">window_days: {summary["window_days"]} / sample_count: {summary["sample_count"]}</div>
  </div>
  <div class="card kpi">
    <div class="item"><b>latest_strategy</b><div id="kpi-strategy">{summary["latest_strategy"]}</div></div>
    <div class="item"><b>avg_strategy_score</b><div id="kpi-score">{summary["avg_strategy_score"]:.4f}</div></div>
    <div class="item"><b>avg_correction_frequency</b><div id="kpi-cfreq">{summary["avg_correction_frequency"]:.4f}</div></div>
    <div class="item"><b>samples</b><div id="kpi-count">{summary["sample_count"]}</div></div>
  </div>
  <div class="card">
    <h4>Evolution Charts</h4>
    <canvas id="chart-evolution-strategy" width="1100" height="170"></canvas>
    <canvas id="chart-long-trend" width="1100" height="170"></canvas>
    <canvas id="chart-policy-correlation" width="1100" height="170"></canvas>
  </div>
  <div class="card">
    <h4>Timeline Table</h4>
    <table>
      <tr><th>cycle</th><th>date</th><th>strategy</th><th>score</th><th>long(c/v)</th><th>policy</th><th>forecast</th><th>risk / recommended_mode</th></tr>
      <tbody id="table-body"></tbody>
    </table>
  </div>
  <div class="card">
    <h4>Forecast Intelligence v1.0</h4>
    <canvas id="chart-forecast" width="1100" height="170"></canvas>
    <div style="font-size:12px;color:#475569;margin-top:6px">forecast_drift vs drift_final（薄い点はconfidence）</div>
  </div>
    <div class="card">
      <h4>Action Effect Stream</h4>
      <canvas id="chart-actions" width="1100" height="120"></canvas>
      <div style="font-size:12px;color:#475569;margin-top:6px">applied_heal_actions + applied_schedule_changes per cycle</div>
      <table style="margin-top:8px"><tr><th>cycle</th><th>timestamp</th><th>actions</th></tr><tbody id="table-actions"></tbody></table>
    </div>
    <div class="card">
      <h4>Correlation Explorer</h4>
      <div class="toolbar">
        <button id="corr-scatter" class="btn">Scatter</button>
        <button id="corr-heatmap" class="btn">Heatmap</button>
        <button id="corr-regression" class="btn">Regression</button>
      </div>
      <canvas id="chart-corr" width="1100" height="260" style="display:block"></canvas>
      <!-- ▼▼ Correlation Explorer: Heatmap Tab (embedded) ▼▼ -->
        <div class="tab-content" id="tab-corr-heatmap" style="display:none;">
        <h3>Correlation Heatmap (Pearson)</h3>
        <canvas id="corr-heatmap-canvas" width="600" height="480"
          style="border:1px solid #333; margin-top:10px;"></canvas>
        <div id="corr-heatmap-tooltip"
             style="position:absolute; padding:6px 10px; background:#111; color:#fff;
              border-radius:6px; font-size:12px; pointer-events:none; display:none; z-index:9999; box-shadow:0 6px 18px rgba(15,23,42,0.18); max-width:320px; white-space:nowrap;">
        </div>
            </div>
      <!-- ▲▲ Heatmap Tab ▲▲ -->
      <div id="corr-info" style="font-size:12px;color:#475569;margin-top:6px"></div>
      <table style="margin-top:8px"><tr><th>variable</th><th>pearson</th><th>slope</th><th>count</th></tr><tbody id="table-corr"></tbody></table>
    </div>
  <script>
    const DATA = {data_json};
    const ACTIVE_DEFAULT = "{active_key}";
    let active = DATA[ACTIVE_DEFAULT] ? ACTIVE_DEFAULT : (DATA["7"] ? "7" : Object.keys(DATA)[0]);

    function drawEvolutionStrategyTimeline(tl) {{
      const canvas = document.getElementById("chart-evolution-strategy");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const bw = Math.max(8, w / tl.length - 2);
      tl.forEach((row, i) => {{
        const x = pad + i * (w / tl.length);
        const bh = (Math.max(1, Number(row.strategy_value || 1)) / 4.0) * h;
        const y = pad + h - bh;
        ctx.fillStyle = row.strategy_color || "#64748b";
        ctx.fillRect(x, y, bw, bh);
      }});

      const vals = tl.map(x => Number(x.strategy_score || 0));
      const minV = Math.min(...vals, 0);
      const maxV = Math.max(...vals, 1);
      const scale = (v) => {{
        if (maxV === minV) return pad + h / 2;
        return pad + h - ((v - minV) / (maxV - minV)) * h;
      }};
      ctx.strokeStyle = "#0f172a";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      vals.forEach((v, i) => {{
        const x = pad + (vals.length === 1 ? 0 : (w * i / (vals.length - 1)));
        const y = scale(v);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }});
      ctx.stroke();
    }}

    function drawActionEffectStream(tl, s) {{
      const canvas = document.getElementById("chart-actions");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0,0,canvas.width,canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad*2;
      const h = canvas.height - pad*2;
      const counts = (s.action_count_series || []).map(x => Number(x || 0));
      const maxV = Math.max(1, ...counts);
      const bw = Math.max(6, w / tl.length - 2);
      counts.forEach((c,i)=>{{
        const x = pad + i * (w / tl.length);
        const hh = (c / maxV) * h;
        ctx.fillStyle = '#10b981';
        ctx.fillRect(x, pad + (h - hh), bw, Math.max(2, hh));
      }});

      // populate actions table
      const body = document.getElementById('table-actions');
      body.innerHTML = '';
      tl.forEach((r)=>{{
        const tr = document.createElement('tr');
        const acts = r.actions || {{}};
        const items = [].concat(acts.applied_heal_actions || [], acts.applied_schedule_changes || []);
        const txt = items.map(it => (typeof it === 'string' ? it : (it.description || JSON.stringify(it)))).slice(0,5).join('; ');
        tr.innerHTML = `<td>${{r.cycle_id}}</td><td>${{String(r.timestamp||"").slice(0,10)}}</td><td>${{txt}}</td>`;
        body.appendChild(tr);
      }});
    }}

    function drawLongTrendView(tl) {{
      const canvas = document.getElementById("chart-long-trend");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const cidx = tl.map(x => Number((x.long_trend||{{}}).c_index || 0));
      const vavg = tl.map(x => Number((x.long_trend||{{}}).variance || 0));
      const cfreq = tl.map(x => Number((x.correction||{{}}).frequency || 0));
      const minV = Math.min(...cidx, ...vavg, ...cfreq, 0);
      const maxV = Math.max(...cidx, ...vavg, ...cfreq, 1);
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
      drawLine(cidx, "#2563eb");
      drawLine(vavg, "#dc2626");
      drawLine(cfreq, "#7c3aed");
    }}

    function drawPolicyEvolutionCorrelation(tl) {{
      const canvas = document.getElementById("chart-policy-correlation");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      if (!tl || tl.length === 0) return;
      const pad = 18;
      const w = canvas.width - pad * 2;
      const h = canvas.height - pad * 2;
      const rows = ["risk_taking", "normal", "conservative", "rebuild_views", "adjust_fuse", "halt"];
      const cols = ["expansion", "consolidation", "stabilization", "reconstruction"];
      const counts = {{}};
      tl.forEach((x) => {{
        const key = `${{x.policy_mode}}|${{x.strategy}}`;
        counts[key] = (counts[key] || 0) + 1;
      }});
      const maxCount = Math.max(1, ...Object.values(counts));
      const cw = w / cols.length;
      const ch = h / rows.length;
      rows.forEach((r, ri) => {{
        cols.forEach((c, ci) => {{
          const key = `${{r}}|${{c}}`;
          const n = Number(counts[key] || 0);
          const alpha = n / maxCount;
          ctx.fillStyle = `rgba(37,99,235,${{0.08 + alpha * 0.75}})`;
          ctx.fillRect(pad + ci * cw, pad + ri * ch, cw - 2, ch - 2);
        }});
      }});
    }}

    // Correlation Explorer rendering
    let corrView = 'scatter';
    document.getElementById('corr-scatter').addEventListener('click', () => {{ corrView = 'scatter'; render(active); }});
    document.getElementById('corr-heatmap').addEventListener('click', () => {{ corrView = 'heatmap'; render(active); }});
    document.getElementById('corr-regression').addEventListener('click', () => {{ corrView = 'regression'; render(active); }});

    // Tooltip helpers: show/hide with viewport clamping
    function showTooltip(el, e, html) {{
      if (!el) return;
      try {{
        el.innerHTML = html || '';
        el.style.display = 'block';
        el.style.position = 'absolute';
        el.style.zIndex = '9999';
        // ensure some sensible defaults if inline styles missing
        el.style.padding = el.style.padding || '6px 10px';
        el.style.borderRadius = el.style.borderRadius || '6px';
        // measure after making visible
        const rect = el.getBoundingClientRect();
        const pageX = (e && (e.pageX || (e.clientX + window.scrollX))) || 0;
        const pageY = (e && (e.pageY || (e.clientY + window.scrollY))) || 0;
        let left = pageX + 10;
        let top = pageY + 10;
        const vw = Math.max(document.documentElement.clientWidth || 0, window.innerWidth || 0);
        const vh = Math.max(document.documentElement.clientHeight || 0, window.innerHeight || 0);
        // clamp horizontally
        if (left + rect.width > vw - 8) left = Math.max(8, vw - rect.width - 8);
        if (top + rect.height > vh - 8) top = Math.max(8, vh - rect.height - 8);
        el.style.left = left + 'px';
        el.style.top = top + 'px';
      }} catch (err) {{ /* best-effort */ }}
    }}

    function hideTooltip(el) {{ if (!el) return; try {{ el.style.display = 'none'; }} catch (e) {{}} }}

    function drawCorrelationExplorer(tl, s) {{
      const canvas = document.getElementById('chart-corr');
      const ctx = canvas.getContext('2d');
      ctx.clearRect(0,0,canvas.width,canvas.height);
      const corr = (s && s.correlation) ? s.correlation : null;
      const vars = (corr && corr.ranked) ? corr.ranked : [];
      // populate table
      const tbody = document.getElementById('table-corr');
      tbody.innerHTML = '';
      vars.forEach(v => {{
        const tr = document.createElement('tr');
        tr.innerHTML = `<td>${{v.name}}</td><td>${{v.pearson}}</td><td>${{v.slope}}</td><td>${{v.count}}</td>`;
        tbody.appendChild(tr);
      }});

      const info = document.getElementById('corr-info');
      if (!vars.length) {{ info.textContent = 'No correlation data available for this window.'; return; }}

      info.textContent = `Top variable: ${{vars[0].name}} (pearson=${{vars[0].pearson}})`;

      // manage heatmap tab display and delegate rendering
      const chartCorrEl = document.getElementById('chart-corr');
      const heatTab = document.getElementById('tab-corr-heatmap');
      if (corrView === 'heatmap') {{
        if (chartCorrEl) chartCorrEl.style.display = 'none';
        if (heatTab) heatTab.style.display = 'block';
        try {{ renderCorrelationHeatmap(s); }} catch (e) {{ console.error('heatmap render error', e); }}
        return;
      }} else {{
        if (heatTab) heatTab.style.display = 'none';
        if (chartCorrEl) chartCorrEl.style.display = 'block';
      }}

      if (corrView === 'regression') {{
        if (chartCorrEl) chartCorrEl.style.display = 'block';
        if (heatTab) heatTab.style.display = 'none';
        try {{ renderCorrelationRegression(s); }} catch (e) {{ console.error('regression render error', e); }}
        return;
      }}

      // delegate scatter rendering to multi-plot renderer
      if (corrView === 'scatter') {{
        try {{ renderCorrelationScatter(s); }} catch (e) {{ console.error('scatter render error', e); info.textContent = 'Scatter render failed'; }}
        return;
      }}
    }}

    // Heatmap renderer: builds pairwise Pearson mapping from server data or falls back to timeline
    function renderCorrelationHeatmap(s) {{
      const canvas = document.getElementById('corr-heatmap-canvas');
      const tooltip = document.getElementById('corr-heatmap-tooltip');
      if (!canvas) return;
      const ctx = canvas.getContext('2d');
      ctx.clearRect(0,0,canvas.width,canvas.height);

      // helper: compute pearson for two arrays
      function pearson(a, b) {{
        if (!a || !b || a.length < 2 || b.length < 2) return NaN;
        const n = Math.min(a.length, b.length);
        let sumA = 0, sumB = 0, sumAA = 0, sumBB = 0, sumAB = 0;
        for (let i = 0; i < n; i++) {{
          const x = Number(a[i]); const y = Number(b[i]);
          if (isNaN(x) || isNaN(y)) continue;
          sumA += x; sumB += y; sumAA += x * x; sumBB += y * y; sumAB += x * y;
        }}
        const nn = n;
        const num = (nn * sumAB - sumA * sumB);
        const den = Math.sqrt(Math.max(0, (nn * sumAA - sumA * sumA) * (nn * sumBB - sumB * sumB)));
        if (den === 0) return NaN;
        return num / den;
      }}

      // value extractor
      function valFor(r, name) {{
        if (!r) return NaN;
        if (name === 'forecast') return Number((r.drift_forecast||{{}}).forecast_drift || NaN);
        if (name === 'strategy_score') return Number(r.strategy_score || NaN);
        if (name === 'c_index') return Number((r.long_trend||{{}}).c_index || NaN);
        if (name === 'variance') return Number((r.long_trend||{{}}).variance || NaN);
        if (name === 'confidence') return Number((r.drift_forecast||{{}}).forecast_confidence || NaN);
        // fallback
        return Number(r[name] || NaN);
      }}

      // determine variable list
      let vars = [];
      if (s && s.correlation && Array.isArray(s.correlation.variables) && s.correlation.variables.length) {{
        vars = s.correlation.variables.map(v => String(v.name));
      }} else if (s && s.timeline && s.timeline.length) {{
        // default candidates
        vars = ['forecast','strategy_score','c_index','variance','confidence'];
      }} else {{
        return;
      }}

      // build pairwise correlation map from timeline
      const corr = {{}};
      const tl = s.timeline || [];
      for (let i = 0; i < vars.length; i++) {{
        for (let j = 0; j < vars.length; j++) {{
          const a = []; const b = [];
          tl.forEach(r => {{ const va = valFor(r, vars[i]); const vb = valFor(r, vars[j]); if (!isNaN(va) && !isNaN(vb)) {{ a.push(va); b.push(vb); }} }});
          const p = pearson(a, b);
          corr[`${{vars[i]}}_${{vars[j]}}`] = isNaN(p) ? null : Number(p.toFixed(6));
        }}
      }}

      // draw heatmap
      const uniqVars = vars;
      const size = Math.min(36, Math.floor(Math.min(canvas.width, canvas.height) / Math.max(uniqVars.length, 6)));
      ctx.fillStyle = '#fafafa'; ctx.fillRect(0,0,canvas.width,canvas.height);

      uniqVars.forEach((rowVar, r) => {{
        uniqVars.forEach((colVar, c) => {{
          const key = `${{rowVar}}_${{colVar}}`;
          const v = corr[key];
          if (v === null || Number.isNaN(v)) {{ ctx.fillStyle = '#cccccc'; }} else {{ const red = Math.floor(((v + 1) / 2) * 255); const blue = Math.floor(((1 - v) / 2) * 255); ctx.fillStyle = `rgb(${{red}},240,${{blue}})`; }}
          ctx.fillRect(c * size, r * size, size, size);
          ctx.strokeStyle = '#333'; ctx.strokeRect(c * size, r * size, size, size);
        }});
      }});

      // labels
      ctx.fillStyle = '#000'; ctx.font = '12px sans-serif';
      uniqVars.forEach((v,i) => {{ ctx.fillText(v, i * size + 4, 12); ctx.fillText(v, 4, i * size + 24); }});

      // tooltip
      canvas.addEventListener('mousemove', (e) => {{
        const rect = canvas.getBoundingClientRect();
        const x = e.clientX - rect.left; const y = e.clientY - rect.top;
        const col = Math.floor(x / size); const row = Math.floor(y / size);
        if (col < 0 || col >= uniqVars.length || row < 0 || row >= uniqVars.length) {{ tooltip.style.display = 'none'; return; }}
        const rowVar = uniqVars[row]; const colVar = uniqVars[col]; const key = `${{rowVar}}_${{colVar}}`;
        const val = corr[key];
        showTooltip(tooltip, e, `${{rowVar}} → ${{colVar}}<br>pearson: ${{val === null ? 'NaN' : val}}`);
      }});
      canvas.addEventListener('mouseleave', () => {{ hideTooltip(tooltip); }});
      // click: find point with max |a-b| and jump to its cycle
      if (canvas._heatClick) canvas.removeEventListener('click', canvas._heatClick);
      canvas._heatClick = function(e) {{
        const rect = canvas.getBoundingClientRect(); const x = e.clientX - rect.left; const y = e.clientY - rect.top;
        const col = Math.floor(x / size); const row = Math.floor(y / size);
        if (col < 0 || col >= uniqVars.length || row < 0 || row >= uniqVars.length) return;
        const rowVar = uniqVars[row]; const colVar = uniqVars[col];
        // find cycle with largest abs difference between the two variables
        const tl = s.timeline || [];
        let best = null; let bestVal = -1;
        tl.forEach(r => {{
          const va = valFor(r, rowVar); const vb = valFor(r, colVar);
          if (isNaN(va) || isNaN(vb)) return;
          const d = Math.abs(va - vb);
          if (d > bestVal) {{ bestVal = d; best = r; }}
        }});
        if (best && best.cycle_id) {{ jumpToCycle(best.cycle_id); }}
      }};
      canvas.addEventListener('click', canvas._heatClick);
    }}

    // Scatter renderer: small-multiples of variables vs drift_final with hover showing cycle_id
    function renderCorrelationScatter(s) {{
      const canvas = document.getElementById('chart-corr');
      if (!canvas) return;
      const ctx = canvas.getContext('2d');
      ctx.clearRect(0,0,canvas.width,canvas.height);
      const tooltip = document.getElementById('corr-heatmap-tooltip') || null;

      let vars = [];
      if (s && s.correlation && Array.isArray(s.correlation.ranked) && s.correlation.ranked.length) {{
        vars = s.correlation.ranked.map(x => String(x.name));
      }} else {{
        vars = ['forecast','strategy_score','c_index','variance','confidence'];
      }}

      const tl = s.timeline || [];
      // prepare data arrays with cycle ids
      const series = vars.map(name => {{
        const pts = [];
        tl.forEach(r => {{
          let x = NaN;
          if (name === 'forecast') x = Number((r.drift_forecast||{{}}).forecast_drift || NaN);
          else if (name === 'strategy_score') x = Number(r.strategy_score || NaN);
          else if (name === 'c_index') x = Number((r.long_trend||{{}}).c_index || NaN);
          else if (name === 'variance') x = Number((r.long_trend||{{}}).variance || NaN);
          else if (name === 'confidence') x = Number((r.drift_forecast||{{}}).forecast_confidence || NaN);
          const y = Number(r.drift_final || NaN);
          if (!isNaN(x) && !isNaN(y)) pts.push({{x:x,y:y,cycle_id:r.cycle_id,timestamp:r.timestamp}});
        }});
        return pts;
      }});

      // layout: grid of small plots
      const pad = 12; const gap = 12;
      const w = canvas.width - pad*2; const h = canvas.height - pad*2;
      const cols = Math.min(3, Math.max(1, Math.ceil(Math.sqrt(vars.length))));
      const rows = Math.ceil(vars.length / cols);
      const cellW = Math.floor((w - gap*(cols-1)) / cols);
      const cellH = Math.floor((h - gap*(rows-1)) / rows);

      // draw each cell
      for (let i = 0; i < vars.length; i++) {{
        const col = i % cols; const row = Math.floor(i / cols);
        const x0 = pad + col * (cellW + gap); const y0 = pad + row * (cellH + gap);
        const pts = series[i];
        // axes box
        ctx.strokeStyle = '#e6eef8'; ctx.strokeRect(x0, y0, cellW, cellH);
        if (!pts.length) {{ ctx.fillStyle = '#94a3b8'; ctx.fillText(vars[i] + ' (no data)', x0+6, y0+14); continue; }}
        const xs = pts.map(p => p.x); const ys = pts.map(p => p.y);
        const minX = Math.min(...xs); const maxX = Math.max(...xs);
        const minY = Math.min(...ys); const maxY = Math.max(...ys);
        const scaleX = v => x0 + 6 + ((v - minX) / (maxX - minX || 1)) * (cellW - 12);
        const scaleY = v => y0 + cellH - 6 - ((v - minY) / (maxY - minY || 1)) * (cellH - 12);
        // points
        ctx.fillStyle = 'rgba(37,99,235,0.9)';
        pts.forEach(p => {{ const cx = scaleX(p.x); const cy = scaleY(p.y); ctx.beginPath(); ctx.arc(cx, cy, 3, 0, Math.PI*2); ctx.fill(); p._px = cx; p._py = cy; }});
        // labels
        ctx.fillStyle = '#0f172a'; ctx.font = '12px sans-serif'; ctx.fillText(vars[i], x0+6, y0+12);
      }}

      // hover: show cycle_id near cursor when over a point
      // remove previous handler if any
      if (canvas._scatterHandler) canvas.removeEventListener('mousemove', canvas._scatterHandler);
      canvas._scatterHandler = function(e) {{
        const rect = canvas.getBoundingClientRect(); const mx = e.clientX - rect.left; const my = e.clientY - rect.top;
        let found = null;
        for (let i = 0; i < series.length; i++) {{
          const pts = series[i];
          for (let j = 0; j < pts.length; j++) {{
            const p = pts[j];
            if (!p._px) continue;
            const dx = p._px - mx; const dy = p._py - my; const d2 = dx*dx + dy*dy;
            if (d2 <= 9) {{ found = p; break; }}
          }}
          if (found) break;
        }}
        const tt = document.getElementById('corr-heatmap-tooltip');
        if (found && tt) {{ showTooltip(tt, e, `cycle:${{found.cycle_id}}<br>${{String(found.timestamp||'')}}`); }}
        else if (tt) hideTooltip(tt);
      }};
      canvas.addEventListener('mousemove', canvas._scatterHandler);
      // click on scatter point -> jump to its cycle
      if (canvas._scatterClick) canvas.removeEventListener('click', canvas._scatterClick);
      canvas._scatterClick = function(e) {{
        const rect = canvas.getBoundingClientRect(); const mx = e.clientX - rect.left; const my = e.clientY - rect.top;
        let found = null;
        for (let i = 0; i < series.length; i++) {{
          const pts = series[i];
          for (let j = 0; j < pts.length; j++) {{
            const p = pts[j];
            if (!p._px) continue;
            const dx = p._px - mx; const dy = p._py - my; const d2 = dx*dx + dy*dy;
            if (d2 <= 9) {{ found = p; break; }}
          }}
          if (found) break;
        }}
        if (found && found.cycle_id) {{ jumpToCycle(found.cycle_id); }}
      }};
      canvas.addEventListener('click', canvas._scatterClick);
    }}

    // Regression renderer: display slope/intercept and R^2 (pearson^2) ranking
    function renderCorrelationRegression(s) {{
      const canvas = document.getElementById('chart-corr');
      if (!canvas) return;
      const ctx = canvas.getContext('2d');
      ctx.clearRect(0,0,canvas.width,canvas.height);
      const tooltip = document.getElementById('corr-heatmap-tooltip');

      const vars = (s && s.correlation && Array.isArray(s.correlation.ranked)) ? s.correlation.ranked : [];
      if (!vars.length) {{ ctx.fillStyle = '#0f172a'; ctx.fillText('No regression data available', 20, 20); return; }}

      const pad = 20; const w = canvas.width - pad*2; const h = canvas.height - pad*2;
      const bw = Math.max(18, Math.floor(h / vars.length) - 6);

      vars.forEach((v, i) => {{
        const y = pad + i * (bw + 6);
        const pear = (v.pearson === null || v.pearson === undefined || isNaN(Number(v.pearson))) ? NaN : Number(v.pearson);
        const r2 = isNaN(pear) ? null : Math.min(1, Math.abs(pear) * Math.abs(pear));
        const fillFrac = r2 === null ? 0 : r2;
        const slope = Number(v.slope || 0);
        // color by slope sign
        ctx.fillStyle = slope >= 0 ? 'rgba(220,38,38,0.7)' : 'rgba(37,99,235,0.7)';
        ctx.fillRect(pad, y, Math.max(2, Math.floor(w * fillFrac)), bw);
        ctx.strokeStyle = '#f1f5f9'; ctx.strokeRect(pad, y, w, bw);
        ctx.fillStyle = '#0f172a'; ctx.font = '12px sans-serif';
        const r2txt = r2 === null ? 'NaN' : r2.toFixed(4);
        ctx.fillText(`${{v.name}}  slope=${{v.slope}}  intercept=${{v.intercept}}  R²=${{r2txt}}`, pad + 6, y + bw / 1.6);
      }});

      // hover tooltip for regression rows
      if (canvas._regressHandler) canvas.removeEventListener('mousemove', canvas._regressHandler);
      canvas._regressHandler = function(e) {{
        const rect = canvas.getBoundingClientRect(); const mx = e.clientX - rect.left; const my = e.clientY - rect.top;
        const idx = Math.floor((my - pad) / (bw + 6));
        if (idx >= 0 && idx < vars.length) {{
          const v = vars[idx]; if (!tooltip) return;
          const pear = (v.pearson === null || v.pearson === undefined || isNaN(Number(v.pearson))) ? 'NaN' : Number(v.pearson).toFixed(6);
          showTooltip(tooltip, e, `${{v.name}}<br>pearson=${{pear}}<br>slope=${{v.slope}}<br>intercept=${{v.intercept}}`);
          return;
        }}
        if (tooltip) hideTooltip(tooltip);
      }};
      canvas.addEventListener('mousemove', canvas._regressHandler);
      // click -> find representative cycle (largest residual) and jump
      if (canvas._regressClick) canvas.removeEventListener('click', canvas._regressClick);
      canvas._regressClick = function(e) {{
        const rect = canvas.getBoundingClientRect(); const mx = e.clientX - rect.left; const my = e.clientY - rect.top;
        const idx = Math.floor((my - pad) / (bw + 6));
        if (!(idx >= 0 && idx < vars.length)) return;
        const v = vars[idx];
        // compute representative cycle by largest abs residual: actual - (slope * x + intercept)
        const tl = s.timeline || [];
        let best = null; let bestVal = -1;
        for (let i = 0; i < tl.length; i++) {{
          const row = tl[i];
          let x = NaN;
          if (v.name === 'forecast') x = Number((row.drift_forecast||{{}}).forecast_drift || NaN);
          else if (v.name === 'strategy_score') x = Number(row.strategy_score || NaN);
          else if (v.name === 'c_index') x = Number((row.long_trend||{{}}).c_index || NaN);
          else if (v.name === 'variance') x = Number((row.long_trend||{{}}).variance || NaN);
          else if (v.name === 'confidence') x = Number((row.drift_forecast||{{}}).forecast_confidence || NaN);
          const y = Number(row.drift_final || NaN);
          if (isNaN(x) || isNaN(y)) continue;
          const slope = Number(v.slope || 0); const intercept = Number(v.intercept || 0);
          const pred = slope * x + intercept; const res = Math.abs(y - pred);
          if (res > bestVal) {{ bestVal = res; best = row; }}
        }}
        if (best && best.cycle_id) {{ jumpToCycle(best.cycle_id); }}
      }};
      canvas.addEventListener('click', canvas._regressClick);
    }}

    // Jump helper: highlight and scroll timeline row matching cycle_id
    function jumpToCycle(cycleId) {{
      try {{
        const tb = document.getElementById('table-body');
        if (!tb) return;
        const rows = Array.from(tb.querySelectorAll('tr'));
        let found = null;
        for (const r of rows) {{
          const td = r.querySelector('td');
          if (!td) continue;
          if (String(td.textContent || td.innerText).trim() === String(cycleId)) {{ found = r; break; }}
        }}
        if (!found) return;
        found.scrollIntoView({{behavior:'smooth', block:'center'}});
        const prev = found.style.background;
        found.style.transition = 'background 0.3s ease';
        found.style.background = 'rgba(250,204,21,0.14)';
        setTimeout(() => {{ found.style.background = prev || ''; }}, 3000);
      }} catch (e) {{ console.error('jumpToCycle error', e); }}
    }}

    function render(windowKey) {{
      const s = DATA[windowKey];
      if (!s) return;
      active = windowKey;
      const tl = s.timeline || [];
      document.getElementById("headline").textContent = `window_days: ${{s.window_days}} / sample_count: ${{s.sample_count}}`;
      document.getElementById("kpi-strategy").textContent = String(s.latest_strategy || "stabilization");
      document.getElementById("kpi-score").textContent = Number(s.avg_strategy_score || 0).toFixed(4);
      document.getElementById("kpi-cfreq").textContent = Number(s.avg_correction_frequency || 0).toFixed(4);
      document.getElementById("kpi-count").textContent = Number(s.sample_count || 0);

      drawEvolutionStrategyTimeline(tl);
      drawLongTrendView(tl);
      drawPolicyEvolutionCorrelation(tl);
        drawForecastChart(tl);
        drawActionEffectStream(tl, s);

      const body = document.getElementById("table-body");
      body.innerHTML = "";
      tl.forEach((r) => {{
        const tr = document.createElement("tr");
        const lt = r.long_trend || {{}};
        const df = (r.drift_forecast || {{}}) || {{}};
        const forecast_val = Number(df.forecast_drift || 0).toFixed(3);
        const conf = Number(df.forecast_confidence || 0).toFixed(2);
        const risk = String(df.risk_level || "");
        const mode = String(df.recommended_mode || "");
        // risk-based background
        let bg = "";
        if (risk === "high") bg = "background: rgba(220,38,38,0.06);";
        else if (risk === "med" || risk === "medium") bg = "background: rgba(250,204,21,0.04);";
        else if (risk === "low") bg = "background: rgba(59,130,246,0.04);";
        tr.setAttribute('style', bg);
        const mode_badge = `<span style=\"display:inline-block;padding:4px 8px;border-radius:8px;font-size:11px;background:#eef2ff;color:#0f172a\">${{mode}}</span>`;
        tr.innerHTML = `<td>${{r.cycle_id}}</td><td>${{String(r.timestamp||"").slice(0,10)}}</td><td>${{r.strategy}}</td><td>${{Number(r.strategy_score||0).toFixed(4)}}</td><td>${{Number(lt.c_index||0).toFixed(4)}} / ${{Number(lt.variance||0).toFixed(4)}}</td><td>${{r.policy_mode}}</td><td>${{forecast_val}} (c:${{conf}})</td><td>${{risk}} ${{mode_badge}}</td>`;
        body.appendChild(tr);
      }});
      document.querySelectorAll(".btn").forEach((b) => b.classList.remove("active"));
      const activeBtn = document.getElementById("window-" + windowKey);
      if (activeBtn) activeBtn.classList.add("active");
    }}

      function drawForecastChart(tl) {{
        const canvas = document.getElementById("chart-forecast");
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0,0,canvas.width,canvas.height);
        if (!tl || tl.length === 0) return;
        const pad = 28;
        const w = canvas.width - pad*2;
        const h = canvas.height - pad*2;
        const fx = tl.map(x => Number((x.drift_forecast||{{}}).forecast_drift || NaN));
        const fy = tl.map(x => Number(x.drift_final || NaN));
          const ferr = tl.map(x => Number(x.forecast_error || NaN));
          const bias = tl.map(x => Number(((x.model_state||{{}}).bias_correction) || 0));
          const alpha = tl.map(x => Number(((x.model_state||{{}}).last_alpha_used) || 0));
        const conf = tl.map(x => Number((x.drift_forecast||{{}}).forecast_confidence || 0));
        const vals = fx.concat(fy).filter(v => !isNaN(v));
        const minV = Math.min(...vals, 0);
        const maxV = Math.max(...vals, 1);
        const scale = (v) => {{ if (isNaN(v)) return pad + h; if (maxV === minV) return pad + h/2; return pad + h - ((v - minV)/(maxV - minV))*h; }};

        // draw actual drift (dots)
        ctx.fillStyle = '#0f172a';
        fy.forEach((v,i) => {{ if (!isNaN(v)) ctx.beginPath(), ctx.arc(pad + (w * i/(fy.length-1||1)), scale(v), 3, 0, Math.PI*2), ctx.fill(); }});

        // draw forecast line
        ctx.strokeStyle = '#2563eb'; ctx.lineWidth = 2; ctx.beginPath();
        fx.forEach((v,i) => {{ const x = pad + (w * i/(fx.length-1||1)); const y = scale(v); if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y); }});
        ctx.stroke();

          // draw forecast error bars (red)
          ferr.forEach((v,i)=>{{ if (!isNaN(v)){{ const x = pad + (w * i/(ferr.length-1||1)); const y0 = scale(0); const yv = scale(v + minV); ctx.fillStyle = 'rgba(220,38,38,0.6)'; const hh = Math.abs(yv - y0); ctx.fillRect(x-4, Math.min(yv,y0), 8, Math.max(2, hh)); }} }});

          // draw bias correction (yellow dashed)
          ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = 1.4; ctx.setLineDash([4,3]); ctx.beginPath();
          bias.forEach((v,i)=>{{ const x = pad + (w * i/(bias.length-1||1)); const y = scale(v + minV); if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y); }});
          ctx.stroke(); ctx.setLineDash([]);

          // draw alpha as thin green line at bottom
          ctx.strokeStyle = '#10b981'; ctx.lineWidth = 1; ctx.beginPath();
          alpha.forEach((v,i)=>{{ const x = pad + (w * i/(alpha.length-1||1)); const y = pad + h - v * (h*0.6); if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y); }});
          ctx.stroke();

          // draw recommended_mode background bands
          tl.forEach((r,i)=>{{ const mode = (r.drift_forecast||{{}}).recommended_mode || ''; const x = pad + (w * i/(tl.length-1||1)); const bw = Math.max(6, w / tl.length - 1); let col = null; if (mode==='rigid') col='rgba(220,38,38,0.06)'; else if (mode==='stable') col='rgba(245,158,11,0.06)'; else if (mode==='exploration') col='rgba(37,99,235,0.04)'; if (col) {{ ctx.fillStyle = col; ctx.fillRect(x - bw/2, pad, bw, h); }} }});

        // draw confidence as translucent circles
        fx.forEach((v,i) => {{ if (!isNaN(v)) {{ const x = pad + (w * i/(fx.length-1||1)); const y = scale(v); const a = Math.max(0.06, Math.min(0.6, conf[i]||0)); ctx.fillStyle = `rgba(37,99,235,${{a}})`; ctx.beginPath(); ctx.arc(x,y,6,0,Math.PI*2); ctx.fill(); }} }});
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
    parser = argparse.ArgumentParser(description="Build civilization evolution dashboard v0.1")
    parser.add_argument("--history-jsonl", required=True)
    parser.add_argument("--output-html", required=True)
    parser.add_argument("--output-json", default="")
    parser.add_argument("--window-days", type=int, default=7)
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    summary = build_civilization_evolution_dashboard(
        history_jsonl=args.history_jsonl,
        output_html=args.output_html,
        output_json=args.output_json,
        window_days=args.window_days,
    )
    print(f"civilization_evolution_dashboard={args.output_html}")
    if args.output_json:
        print(f"civilization_evolution_summary={args.output_json}")
    print(f"civilization_evolution_latest_strategy={summary.get('latest_strategy', 'stabilization')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
