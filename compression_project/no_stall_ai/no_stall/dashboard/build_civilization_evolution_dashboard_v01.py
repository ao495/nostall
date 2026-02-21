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
    summary = {"window_days": int(window_days), "windows": windows_summary, **active}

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
