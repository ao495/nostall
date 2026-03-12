from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: str | Path) -> Dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _extract_entropy_series(summary: Dict[str, Any]) -> List[float]:
    comp = summary.get("generation_competition", [])
    if not isinstance(comp, list):
        comp = []
    cycles = max([int(_safe_float(r.get("generation", 0), 0.0)) for r in comp if isinstance(r, dict)] + [0])
    if cycles <= 0:
        cycles = int(_safe_float(summary.get("config", {}).get("generations", 0), 0.0))
    cycles = max(1, cycles)

    sb = summary.get("sandbox_breaker", {})
    if not isinstance(sb, dict):
        sb = {}
    gens = sb.get("generations", [])
    if not isinstance(gens, list):
        gens = []
    ent_map: Dict[int, float] = {}
    for row in gens:
        if not isinstance(row, dict):
            continue
        g = int(_safe_float(row.get("generation", 0), 0.0))
        if g <= 0:
            continue
        ent_map[g] = _safe_float(row.get("exploration_entropy", 0.0), 0.0)
    return [ent_map.get(i, 0.0) for i in range(1, cycles + 1)]


def _extract_overlay_markers(
    summary: Dict[str, Any],
    jump_events: List[Dict[str, Any]],
    micro_jump_events: List[Dict[str, Any]],
) -> Dict[str, List[Dict[str, Any]]]:
    sb = summary.get("sandbox_breaker", {})
    if not isinstance(sb, dict):
        sb = {}
    gens = sb.get("generations", [])
    if not isinstance(gens, list):
        gens = []

    destruction: List[Dict[str, Any]] = []
    dominance_change: List[Dict[str, Any]] = []
    previous_sid = ""
    for row in gens:
        if not isinstance(row, dict):
            continue
        generation = int(_safe_float(row.get("generation", 0), 0.0))
        entropy = _safe_float(row.get("exploration_entropy", 0.0), 0.0)
        sid = str(row.get("sandbox_dominance", "")).strip()
        if int(_safe_float(row.get("destruction_count_cycle", 0), 0.0)) > 0:
            destruction.append(
                {
                    "generation": generation,
                    "entropy": entropy,
                    "label": "D",
                    "count": int(_safe_float(row.get("destruction_count_cycle", 0), 0.0)),
                }
            )
        if sid and previous_sid and sid != previous_sid:
            dominance_change.append(
                {
                    "generation": generation,
                    "entropy": entropy,
                    "label": "C",
                    "from": previous_sid,
                    "to": sid,
                }
            )
        if sid:
            previous_sid = sid

    jumps: List[Dict[str, Any]] = []
    for row in jump_events:
        if not isinstance(row, dict):
            continue
        generation = int(_safe_float(row.get("cycle", 0), 0.0))
        entropy = _safe_float(row.get("post_entropy", 0.0), 0.0)
        jumps.append(
            {
                "generation": generation,
                "entropy": entropy,
                "label": "J",
                "jump_magnitude": _safe_float(row.get("jump_magnitude", 0.0), 0.0),
                "sandbox": str(row.get("sandbox", "")).strip(),
            }
        )

    micro_jumps: List[Dict[str, Any]] = []
    for row in micro_jump_events:
        if not isinstance(row, dict):
            continue
        generation = int(_safe_float(row.get("cycle", 0), 0.0))
        entropy = _safe_float(row.get("entropy", 0.0), 0.0)
        micro_jumps.append(
            {
                "generation": generation,
                "entropy": entropy,
                "label": "M",
                "gain": _safe_float(row.get("gain", 0.0), 0.0),
                "sandbox": str(row.get("sandbox", "")).strip(),
            }
        )

    return {
        "destruction": destruction,
        "dominance_change": dominance_change,
        "jump": jumps,
        "micro_jump": micro_jumps,
    }


def _aggregate_mean_series(series_list: List[List[float]]) -> List[float]:
    if not series_list:
        return []
    max_len = max(len(s) for s in series_list)
    out: List[float] = []
    for i in range(max_len):
        vals = [s[i] for s in series_list if i < len(s)]
        out.append((sum(vals) / len(vals)) if vals else 0.0)
    return out


def _render_html(payload: Dict[str, Any]) -> str:
    data = json.dumps(payload, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Sandbox Breaker Entropy Plot v01</title>
  <style>
    body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 20px; color: #222; }}
    h1 {{ font-size: 20px; margin: 0 0 12px; }}
    .meta {{ font-size: 13px; color: #666; margin-bottom: 12px; }}
    .wrap {{ max-width: 980px; }}
    canvas {{ width: 100%; height: 420px; border: 1px solid #ddd; background: #fff; }}
    .legend {{ display: flex; gap: 14px; margin-top: 10px; font-size: 13px; }}
    .legend span::before {{ content: ""; display: inline-block; width: 20px; height: 2px; margin-right: 6px; vertical-align: middle; }}
    .baseline::before {{ background: #5f6368; }}
    .breaker::before {{ background: #0b84f3; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Cycle vs Exploration Entropy</h1>
    <div class="meta" id="meta"></div>
    <canvas id="chart" width="980" height="420"></canvas>
    <div class="legend">
      <span class="baseline">baseline</span>
      <span class="breaker">sandbox_breaker</span>
    </div>
  </div>
  <script>
    const DATA = {data};
    const canvas = document.getElementById("chart");
    const ctx = canvas.getContext("2d");
    const baseline = (DATA.series && DATA.series.baseline_mean_entropy) || [];
    const breaker = (DATA.series && DATA.series.sandbox_breaker_mean_entropy) || [];
    const overlay = (DATA.overlay && DATA.overlay.sandbox_breaker) || {{}};
    const maxLen = Math.max(baseline.length, breaker.length, 1);
    const allVals = baseline.concat(breaker);
    const maxY = Math.max(1e-6, ...allVals, 1.0);
    const minY = Math.min(0, ...allVals, 0.0);
    const W = canvas.width, H = canvas.height;
    const L = 52, R = 18, T = 16, B = 34;
    const pw = W - L - R, ph = H - T - B;
    function x(i) {{ return L + (pw * i / Math.max(1, maxLen - 1)); }}
    function y(v) {{ return T + (ph * (1 - ((v - minY) / Math.max(1e-9, maxY - minY)))); }}
    function drawAxes() {{
      ctx.strokeStyle = "#bbb"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(L, T); ctx.lineTo(L, H - B); ctx.lineTo(W - R, H - B); ctx.stroke();
      ctx.fillStyle = "#666"; ctx.font = "12px Segoe UI";
      for (let i = 0; i < 5; i++) {{
        const yy = T + (ph * i / 4);
        const v = (maxY - ((maxY - minY) * i / 4)).toFixed(2);
        ctx.fillText(v, 8, yy + 4);
        ctx.strokeStyle = "#f0f0f0";
        ctx.beginPath(); ctx.moveTo(L, yy); ctx.lineTo(W - R, yy); ctx.stroke();
      }}
      ctx.fillText("cycle", W / 2 - 16, H - 8);
    }}
    function drawLine(arr, color) {{
      if (!arr.length) return;
      ctx.strokeStyle = color; ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(x(0), y(arr[0]));
      for (let i = 1; i < arr.length; i++) ctx.lineTo(x(i), y(arr[i]));
      ctx.stroke();
    }}
    function drawMarkers(items, color) {{
      ctx.fillStyle = color;
      ctx.strokeStyle = color;
      ctx.font = "12px Segoe UI";
      for (const item of items || []) {{
        const px = x(Math.max(0, Number(item.generation || 1) - 1));
        const py = y(Number(item.entropy || 0));
        ctx.beginPath();
        ctx.arc(px, py, 4, 0, Math.PI * 2);
        ctx.fill();
        ctx.fillText(String(item.label || ""), px + 6, py - 6);
      }}
    }}
    drawAxes();
    drawLine(baseline, "#5f6368");
    drawLine(breaker, "#0b84f3");
    drawMarkers(overlay.destruction, "#c0392b");
    drawMarkers(overlay.dominance_change, "#f39c12");
    drawMarkers(overlay.jump, "#16a085");
    drawMarkers(overlay.micro_jump, "#8e44ad");
    const cmp = DATA.comparison || {{}};
    document.getElementById("meta").textContent =
      `delta_entropy_mean=${{Number(cmp.exploration_entropy_mean_delta || 0).toFixed(4)}}, ` +
      `delta_jump_freq_mean=${{Number(cmp.jump_frequency_mean_delta || 0).toFixed(4)}}, ` +
      `delta_micro_jump_freq_mean=${{Number(cmp.micro_jump_frequency_mean_delta || 0).toFixed(4)}}`;
  </script>
</body>
</html>
"""


def build_sandbox_breaker_entropy_plot_v01(
    *,
    benchmark_summary_json: str = "no_stall/research/sandbox_breaker/benchmarks/benchmark_v01/benchmark_summary.json",
    output_json: str = "no_stall/research/sandbox_breaker/benchmarks/benchmark_v01/entropy_plot_v01.json",
    output_html: str = "no_stall/research/sandbox_breaker/benchmarks/benchmark_v01/entropy_plot_v01.html",
) -> Dict[str, Any]:
    bench = _read_json(benchmark_summary_json)
    rows = bench.get("rows", [])
    if not isinstance(rows, list):
        rows = []
    mode_series: Dict[str, List[List[float]]] = {"baseline": [], "sandbox_breaker": []}
    representative_overlay: Dict[str, List[Dict[str, Any]]] = {
        "destruction": [],
        "dominance_change": [],
        "jump": [],
        "micro_jump": [],
    }
    for row in rows:
        if not isinstance(row, dict):
            continue
        mode = str(row.get("mode", "")).strip()
        if mode not in mode_series:
            continue
        run_summary_path = str(row.get("summary_json", "")).strip()
        if not run_summary_path:
            continue
        run_summary = _read_json(run_summary_path)
        mode_series[mode].append(_extract_entropy_series(run_summary))
        if (
            mode == "sandbox_breaker"
            and not representative_overlay["destruction"]
            and not representative_overlay["dominance_change"]
            and not representative_overlay["jump"]
            and not representative_overlay["micro_jump"]
        ):
            jump_payload = _read_json(Path(run_summary_path).with_name("jump_events_v01.json"))
            jump_events = jump_payload.get("events", []) if isinstance(jump_payload, dict) else []
            micro_jump_events = jump_payload.get("micro_events", []) if isinstance(jump_payload, dict) else []
            if not isinstance(jump_events, list):
                jump_events = []
            if not isinstance(micro_jump_events, list):
                micro_jump_events = []
            representative_overlay = _extract_overlay_markers(run_summary, jump_events, micro_jump_events)

    baseline_mean = _aggregate_mean_series(mode_series["baseline"])
    breaker_mean = _aggregate_mean_series(mode_series["sandbox_breaker"])
    payload = {
        "version": "v0.1",
        "input": str(benchmark_summary_json),
        "series": {
            "baseline_mean_entropy": baseline_mean,
            "sandbox_breaker_mean_entropy": breaker_mean,
        },
        "overlay": {
            "sandbox_breaker": representative_overlay,
        },
        "comparison": bench.get("comparison", {}),
    }

    out_json = Path(output_json)
    out_html = Path(output_html)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_html.write_text(_render_html(payload), encoding="utf-8")
    return payload


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build cycle vs exploration entropy plot from benchmark results")
    p.add_argument(
        "--benchmark-summary-json",
        default="no_stall/research/sandbox_breaker/benchmarks/benchmark_v01/benchmark_summary.json",
    )
    p.add_argument(
        "--output-json",
        default="no_stall/research/sandbox_breaker/benchmarks/benchmark_v01/entropy_plot_v01.json",
    )
    p.add_argument(
        "--output-html",
        default="no_stall/research/sandbox_breaker/benchmarks/benchmark_v01/entropy_plot_v01.html",
    )
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = build_sandbox_breaker_entropy_plot_v01(
        benchmark_summary_json=args.benchmark_summary_json,
        output_json=args.output_json,
        output_html=args.output_html,
    )
    print(json.dumps({"baseline_points": len(payload["series"]["baseline_mean_entropy"]), "sandbox_points": len(payload["series"]["sandbox_breaker_mean_entropy"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
