"""Build Civilization Dashboard MVP JSON/HTML."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from typing import Any, Dict, List


def _clip(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(row, dict):
                rows.append(row)
    except OSError:
        return []
    return rows


def _append_jsonl(path: Path, row: Dict[str, Any], max_rows: int = 120) -> List[Dict[str, Any]]:
    rows = _load_jsonl(path)
    rows.append(row)
    rows = rows[-max_rows:]
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + ("\n" if rows else "")
    path.write_text(text, encoding="utf-8")
    return rows


def _ema(values: List[float], alpha: float = 0.35) -> List[float]:
    if not values:
        return []
    out = [values[0]]
    for i in range(1, len(values)):
        out.append(alpha * values[i] + (1.0 - alpha) * out[i - 1])
    return out


def _forecast_next(values: List[float], lo: float, hi: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return _clip(values[-1], lo, hi)
    ema = _ema(values, alpha=0.35)
    slope = ema[-1] - ema[-2]
    return _clip(ema[-1] + 0.7 * slope, lo, hi)


def _forecast_confidence(values: List[float]) -> float:
    if not values:
        return 0.0
    n = len(values)
    if n == 1:
        return 0.35
    vol = pstdev(values) if n >= 2 else 0.0
    base = 0.45 + min(0.45, n * 0.04)
    penalty = min(0.35, vol * 0.8)
    return _clip(base - penalty, 0.2, 0.95)


def _slope(values: List[float]) -> float:
    if len(values) < 2:
        return 0.0
    return values[-1] - values[0]


def _trend_label(values: List[float], eps: float = 0.02) -> str:
    s = _slope(values)
    if s > eps:
        return "up"
    if s < -eps:
        return "down"
    return "flat"


def _reward_detail_mix(weights_history: List[Dict[str, Any]]) -> Dict[str, float]:
    keys = [
        "success",
        "goal_progress",
        "goal_reached",
        "runtime_eff",
        "drift_penalty",
        "failure_penalty",
    ]
    acc = {k: 0.0 for k in keys}
    count = 0
    for row in weights_history:
        if not isinstance(row, dict):
            continue
        detail = row.get("reward_detail", {})
        if not isinstance(detail, dict):
            continue
        count += 1
        for k in keys:
            acc[k] += _safe_float(detail.get(k), 0.0)
    if count <= 0:
        return acc
    for k in keys:
        acc[k] = acc[k] / count
    return acc


def build_payload(
    map_viewer_data: Dict[str, Any],
    reasoner_data: Dict[str, Any],
    history_rows: List[Dict[str, Any]] | None = None,
) -> Dict[str, Any]:
    nodes = map_viewer_data.get("nodes", [])
    edges = map_viewer_data.get("edges", [])
    weights_hist = map_viewer_data.get("weights_history", [])
    if not isinstance(nodes, list):
        nodes = []
    if not isinstance(edges, list):
        edges = []
    if not isinstance(weights_hist, list):
        weights_hist = []

    mini_count = len(nodes)
    active_count = sum(1 for n in nodes if _safe_float((n or {}).get("pass_count"), 0.0) > 0)
    active_ratio = (active_count / mini_count) if mini_count > 0 else 0.0

    success_rates = [_safe_float((e or {}).get("success_rate"), 0.0) for e in edges]
    global_success_rate = mean(success_rates) if success_rates else 0.0

    drift_vals: List[float] = []
    reward_vals: List[float] = []
    w_imp: List[float] = []
    w_goal: List[float] = []
    w_danger: List[float] = []
    for r in weights_hist:
        if not isinstance(r, dict):
            continue
        drift_vals.append(_safe_float(((r.get("reward_detail") or {}).get("drift_penalty")), 0.0))
        reward_vals.append(_safe_float(r.get("reward"), 0.0))
        w_imp.append(_safe_float(r.get("importance"), 0.0))
        w_goal.append(_safe_float(r.get("goal"), 0.0))
        w_danger.append(_safe_float(r.get("danger"), 0.0))
    global_drift_avg = mean(drift_vals) if drift_vals else 0.0
    global_reward_avg = mean(reward_vals) if reward_vals else 0.0

    reasoner_report = reasoner_data.get("report", {}) if isinstance(reasoner_data, dict) else {}
    coherence_avg = _safe_float(reasoner_report.get("average_core_score_after"), global_success_rate)
    law_density = _clip((global_success_rate + max(0.0, global_reward_avg)) / 2.0, 0.0, 1.0)

    imp_vals = [_safe_float((n or {}).get("node_importance_final", (n or {}).get("node_importance", 0.0),), 0.0) for n in nodes]
    bins = [0, 0, 0]
    for v in imp_vals:
        if v >= 0.67:
            bins[2] += 1
        elif v >= 0.34:
            bins[1] += 1
        else:
            bins[0] += 1
    attractor_count = sum(1 for b in bins if b > 0)
    if len(reward_vals) >= 2:
        attractor_shift_rate = _clip(abs(reward_vals[-1] - reward_vals[0]), 0.0, 1.0)
    else:
        attractor_shift_rate = 0.0

    mix = _reward_detail_mix(weights_hist)
    total_abs = (
        abs(mix["success"])
        + abs(mix["goal_progress"])
        + abs(mix["goal_reached"])
        + abs(mix["runtime_eff"])
        + abs(mix["drift_penalty"])
        + abs(mix["failure_penalty"])
    )
    negative_pressure_index = (
        (abs(mix["drift_penalty"]) + abs(mix["failure_penalty"])) / total_abs if total_abs > 0 else 0.0
    )

    if negative_pressure_index > 0.45 or global_drift_avg < -0.12:
        phase_label = "explore"
        phase_confidence = _clip(0.55 + negative_pressure_index * 0.4, 0.0, 1.0)
    elif coherence_avg >= 0.65 and attractor_shift_rate <= 0.20:
        phase_label = "stabilize"
        phase_confidence = _clip(0.60 + coherence_avg * 0.3, 0.0, 1.0)
    else:
        phase_label = "expand"
        phase_confidence = _clip(0.50 + max(0.0, global_reward_avg) * 0.5, 0.0, 1.0)

    anomaly_flags: List[str] = []
    if global_drift_avg < -0.20:
        anomaly_flags.append("drift_spike")
    if law_density < 0.30:
        anomaly_flags.append("law_density_drop")
    if global_reward_avg < -0.15:
        anomaly_flags.append("reward_collapse")

    history_rows = history_rows if isinstance(history_rows, list) else []
    hist_drift = [_safe_float((r or {}).get("global_drift_avg"), 0.0) for r in history_rows]
    hist_reward = [_safe_float((r or {}).get("global_reward_avg"), 0.0) for r in history_rows]
    hist_law = [_safe_float((r or {}).get("law_density"), 0.0) for r in history_rows]

    series_drift = hist_drift + [global_drift_avg]
    series_reward = hist_reward + [global_reward_avg]
    series_law = hist_law + [law_density]
    conf = mean(
        [
            _forecast_confidence(series_drift),
            _forecast_confidence(series_reward),
            _forecast_confidence(series_law),
        ]
    )

    drift_slope = abs(_slope(series_drift[-7:]))
    reward_down = max(0.0, -_slope(series_reward[-7:]))
    law_vol = pstdev(series_law[-7:]) if len(series_law[-7:]) >= 2 else 0.0
    sri = _clip(
        0.45 * drift_slope + 0.35 * reward_down + 0.20 * law_vol + 0.20 * negative_pressure_index,
        0.0,
        1.0,
    )

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "civilization_overview": {
            "mini_count": mini_count,
            "active_ratio": round(active_ratio, 6),
            "global_success_rate": round(global_success_rate, 6),
            "global_drift_avg": round(global_drift_avg, 6),
            "global_reward_avg": round(global_reward_avg, 6),
        },
        "structure_dynamics": {
            "law_density": round(law_density, 6),
            "coherence_avg": round(coherence_avg, 6),
            "attractor_count": attractor_count,
            "attractor_shift_rate": round(attractor_shift_rate, 6),
        },
        "policy_dynamics": {
            "weights_mean": {
                "importance": round(mean(w_imp), 6) if w_imp else 0.0,
                "goal": round(mean(w_goal), 6) if w_goal else 0.0,
                "danger": round(mean(w_danger), 6) if w_danger else 0.0,
            },
            "weights_std": {
                "importance": round(pstdev(w_imp), 6) if len(w_imp) >= 2 else 0.0,
                "goal": round(pstdev(w_goal), 6) if len(w_goal) >= 2 else 0.0,
                "danger": round(pstdev(w_danger), 6) if len(w_danger) >= 2 else 0.0,
            },
            "reward_detail_mix": {k: round(v, 6) for k, v in mix.items()},
            "negative_pressure_index": round(negative_pressure_index, 6),
        },
        "evolution_signals": {
            "phase_label": phase_label,
            "phase_confidence": round(phase_confidence, 6),
            "anomaly_flags": anomaly_flags,
        },
        "tomorrow_forecast": {
            "tomorrow_drift_avg_forecast": round(_forecast_next(series_drift, -1.0, 1.0), 6),
            "tomorrow_reward_avg_forecast": round(_forecast_next(series_reward, -1.0, 1.0), 6),
            "tomorrow_law_density_forecast": round(_forecast_next(series_law, 0.0, 1.0), 6),
            "forecast_confidence": round(conf, 6),
            "history_points": len(series_drift),
        },
        "weekly_forecast": {
            "window_days": min(7, len(series_drift)),
            "drift_trend_7d": _trend_label(series_drift[-7:]),
            "reward_trend_7d": _trend_label(series_reward[-7:]),
            "law_density_trend_7d": _trend_label(series_law[-7:]),
            "drift_slope_7d": round(_slope(series_drift[-7:]), 6),
            "reward_slope_7d": round(_slope(series_reward[-7:]), 6),
            "law_density_slope_7d": round(_slope(series_law[-7:]), 6),
            "avg_forecast_confidence_7d": round(conf, 6),
        },
        "stability_risk_index": {
            "value": round(sri, 6),
            "components": {
                "drift_slope_7d_abs": round(drift_slope, 6),
                "reward_downward_7d": round(reward_down, 6),
                "law_density_variance_7d": round(law_vol, 6),
                "negative_pressure_index": round(negative_pressure_index, 6),
            },
            "label": "high" if sri >= 0.67 else ("medium" if sri >= 0.34 else "low"),
        },
    }


def _render_html(payload: Dict[str, Any]) -> str:
    overview = payload.get("civilization_overview", {})
    structure = payload.get("structure_dynamics", {})
    policy = payload.get("policy_dynamics", {})
    signals = payload.get("evolution_signals", {})
    forecast = payload.get("tomorrow_forecast", {})
    weekly = payload.get("weekly_forecast", {})
    sri = payload.get("stability_risk_index", {})
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Civilization Dashboard</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f7f9fc; color:#1f2937; }}
    .wrap {{ max-width:1120px; margin:16px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dee9; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:10px; }}
    @media (min-width:900px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    .k {{ color:#4b5563; font-size:13px; }}
    .v {{ font-size:20px; font-weight:700; margin-top:4px; }}
    .badge {{ display:inline-block; padding:4px 8px; border-radius:999px; background:#1f5b8f; color:#fff; font-size:12px; }}
    pre {{ margin:0; white-space:pre-wrap; word-break:break-word; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Civilization Dashboard</h2>
      <div>generated_utc: {payload.get("generated_utc", "")}</div>
    </div>
    <div class="grid">
      <div class="card"><div class="k">Mini Count</div><div class="v">{overview.get("mini_count", 0)}</div></div>
      <div class="card"><div class="k">Active Ratio</div><div class="v">{overview.get("active_ratio", 0):.4f}</div></div>
      <div class="card"><div class="k">Global Success Rate</div><div class="v">{overview.get("global_success_rate", 0):.4f}</div></div>
      <div class="card"><div class="k">Global Reward Avg</div><div class="v">{overview.get("global_reward_avg", 0):.4f}</div></div>
      <div class="card"><div class="k">Law Density</div><div class="v">{structure.get("law_density", 0):.4f}</div></div>
      <div class="card"><div class="k">Coherence Avg</div><div class="v">{structure.get("coherence_avg", 0):.4f}</div></div>
      <div class="card"><div class="k">Attractor Count</div><div class="v">{structure.get("attractor_count", 0)}</div></div>
      <div class="card"><div class="k">Attractor Shift Rate</div><div class="v">{structure.get("attractor_shift_rate", 0):.4f}</div></div>
      <div class="card"><div class="k">Negative Pressure Index</div><div class="v">{policy.get("negative_pressure_index", 0):.4f}</div></div>
      <div class="card"><div class="k">Phase</div><div class="v"><span class="badge">{signals.get("phase_label", "n/a")}</span> {signals.get("phase_confidence", 0):.2f}</div></div>
      <div class="card"><div class="k">Tomorrow Drift Forecast</div><div class="v">{forecast.get("tomorrow_drift_avg_forecast", 0):.4f}</div></div>
      <div class="card"><div class="k">Tomorrow Reward Forecast</div><div class="v">{forecast.get("tomorrow_reward_avg_forecast", 0):.4f}</div></div>
      <div class="card"><div class="k">Tomorrow Law Density Forecast</div><div class="v">{forecast.get("tomorrow_law_density_forecast", 0):.4f}</div></div>
      <div class="card"><div class="k">Forecast Confidence</div><div class="v">{forecast.get("forecast_confidence", 0):.2f}</div></div>
      <div class="card"><div class="k">7d Reward Trend</div><div class="v">{weekly.get("reward_trend_7d", "n/a")} ({weekly.get("reward_slope_7d", 0):.4f})</div></div>
      <div class="card"><div class="k">7d Drift Trend</div><div class="v">{weekly.get("drift_trend_7d", "n/a")} ({weekly.get("drift_slope_7d", 0):.4f})</div></div>
      <div class="card"><div class="k">7d Law Density Trend</div><div class="v">{weekly.get("law_density_trend_7d", "n/a")} ({weekly.get("law_density_slope_7d", 0):.4f})</div></div>
      <div class="card"><div class="k">7d Confidence</div><div class="v">{weekly.get("avg_forecast_confidence_7d", 0):.2f}</div></div>
      <div class="card"><div class="k">Stability Risk Index</div><div class="v">{sri.get("value", 0):.3f} ({sri.get("label", "n/a")})</div></div>
    </div>
    <div class="grid">
      <div class="card"><h3>Policy Dynamics</h3><pre>{json.dumps(policy, ensure_ascii=False, indent=2)}</pre></div>
      <div class="card"><h3>Evolution Signals</h3><pre>{json.dumps(signals, ensure_ascii=False, indent=2)}</pre></div>
      <div class="card"><h3>Stability Risk</h3><pre>{json.dumps(sri, ensure_ascii=False, indent=2)}</pre></div>
    </div>
  </div>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build civilization dashboard MVP.")
    parser.add_argument("--map-viewer-data", default="nostall_os/map_layer/map_viewer_data.json")
    parser.add_argument("--reasoner-data", default="no_stall/research/reasoner_daily_report_data.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/civilization_dashboard_timeseries.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/civilization_dashboard_data.json")
    parser.add_argument("--output-html", default="no_stall/research/civilization_dashboard.html")
    args = parser.parse_args()

    map_data = _load_json(Path(args.map_viewer_data))
    reasoner_data = _load_json(Path(args.reasoner_data))
    history_path = Path(args.history_jsonl)
    history_rows = _load_jsonl(history_path)
    payload = build_payload(map_data, reasoner_data, history_rows=history_rows)
    point = {
        "ts": payload.get("generated_utc", ""),
        "global_drift_avg": payload.get("civilization_overview", {}).get("global_drift_avg", 0.0),
        "global_reward_avg": payload.get("civilization_overview", {}).get("global_reward_avg", 0.0),
        "law_density": payload.get("structure_dynamics", {}).get("law_density", 0.0),
    }
    _append_jsonl(history_path, point, max_rows=120)

    out_json = Path(args.output_json)
    out_html = Path(args.output_html)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_html.write_text(_render_html(payload), encoding="utf-8")
    print(f"civilization_dashboard_data={out_json}")
    print(f"civilization_dashboard_html={out_html}")


if __name__ == "__main__":
    main()
