from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any, Dict, List


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if not path.exists():
        return rows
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
    return rows


def _jump_type(ev: Dict[str, Any]) -> str:
    after_d = bool(ev.get("after_destruction", False))
    after_c = bool(ev.get("after_dominance_change", False))
    if after_c and after_d:
        return "C_AND_D_TO_M"
    if after_c:
        return "C_TO_M"
    if after_d:
        return "D_TO_M"
    return "OTHER"


def _delay_bin(delay: int | None) -> str:
    if delay is None:
        return "NO_SWITCH"
    if delay <= 4:
        return str(delay)
    return "5+"


def _render_html(summary_rows: List[Dict[str, Any]], details_count: int) -> str:
    data = json.dumps(summary_rows, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Switch Jump Delay Histogram v01</title>
  <style>
    body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 20px; color: #222; }}
    .wrap {{ max-width: 1100px; }}
    .meta {{ font-size: 13px; color: #666; margin-bottom: 8px; }}
    canvas {{ width: 100%; height: 460px; border: 1px solid #ddd; background: #fff; }}
    .legend {{ display: flex; gap: 16px; margin-top: 10px; font-size: 13px; }}
    .swatch {{ display: inline-block; width: 12px; height: 12px; margin-right: 6px; vertical-align: middle; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h2>Switch -> Jump Delay Histogram</h2>
    <div class="meta">rows={details_count}</div>
    <canvas id="chart" width="1100" height="460"></canvas>
    <div class="legend">
      <span><span class="swatch" style="background:#1f77b4"></span>C_TO_M</span>
      <span><span class="swatch" style="background:#d62728"></span>D_TO_M</span>
      <span><span class="swatch" style="background:#9467bd"></span>C_AND_D_TO_M</span>
      <span><span class="swatch" style="background:#7f7f7f"></span>OTHER</span>
    </div>
  </div>
  <script>
    const ROWS = {data};
    const TYPES = ["C_TO_M", "D_TO_M", "C_AND_D_TO_M", "OTHER"];
    const BINS = ["0", "1", "2", "3", "4", "5+", "NO_SWITCH"];
    const COLORS = {{
      C_TO_M: "#1f77b4",
      D_TO_M: "#d62728",
      C_AND_D_TO_M: "#9467bd",
      OTHER: "#7f7f7f",
    }};
    const canvas = document.getElementById("chart");
    const ctx = canvas.getContext("2d");
    const W = canvas.width, H = canvas.height;
    const L = 56, R = 16, T = 16, B = 42;
    const pw = W - L - R, ph = H - T - B;
    const by = {{}};
    for (const r of ROWS) {{
      const t = String(r.jump_type || "OTHER");
      const b = String(r.delay_bin || "NO_SWITCH");
      by[t] = by[t] || {{}};
      by[t][b] = Number(r.count || 0);
    }}
    const maxY = Math.max(1, ...ROWS.map(r => Number(r.count || 0)));
    function y(v) {{ return T + (1 - (v / maxY)) * ph; }}
    function drawAxes() {{
      ctx.strokeStyle = "#bbb"; ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(L, T); ctx.lineTo(L, H - B); ctx.lineTo(W - R, H - B);
      ctx.stroke();
      ctx.fillStyle = "#666"; ctx.font = "12px Segoe UI";
      for (let i = 0; i < 5; i++) {{
        const v = Math.round(maxY * (1 - i / 4));
        const yy = y(v);
        ctx.fillText(String(v), 8, yy + 4);
      }}
    }}
    function drawBars() {{
      const groupW = pw / BINS.length;
      const barW = Math.max(4, groupW / (TYPES.length + 1));
      for (let i = 0; i < BINS.length; i++) {{
        const bin = BINS[i];
        const gx = L + (i * groupW);
        ctx.fillStyle = "#444";
        ctx.fillText(bin, gx + groupW / 2 - 10, H - 14);
        for (let j = 0; j < TYPES.length; j++) {{
          const t = TYPES[j];
          const v = Number((by[t] && by[t][bin]) || 0);
          const x = gx + (j * barW) + 4;
          const yy = y(v);
          const hh = (H - B) - yy;
          ctx.fillStyle = COLORS[t];
          ctx.fillRect(x, yy, barW - 2, Math.max(0, hh));
        }}
      }}
    }}
    drawAxes();
    drawBars();
  </script>
</body>
</html>
"""


def build_switch_jump_delay_histogram_v01(
    *,
    benchmark_dir: str,
    output_csv: str,
    output_html: str,
) -> Dict[str, Any]:
    root = Path(benchmark_dir) / "sandbox_breaker"
    detail_rows: List[Dict[str, Any]] = []
    for seed_dir in sorted([p for p in root.glob("seed_*") if p.is_dir()]):
        seed = seed_dir.name
        jump_payload = _read_json(seed_dir / "jump_events_v01.json")
        event_rows = _read_jsonl(seed_dir / "sandbox_breaker_event_log_v01.jsonl")
        switch_cycles = sorted(
            [_safe_int(r.get("generation", 0), 0) for r in event_rows if bool(r.get("dominance_change", False))]
        )
        micro_events = jump_payload.get("micro_events", [])
        if not isinstance(micro_events, list):
            micro_events = []
        for ev in micro_events:
            if not isinstance(ev, dict):
                continue
            jump_cycle = _safe_int(ev.get("cycle", 0), 0)
            if jump_cycle <= 0:
                continue
            prev_switches = [c for c in switch_cycles if c <= jump_cycle]
            last_switch_cycle = max(prev_switches) if prev_switches else None
            delay = (jump_cycle - last_switch_cycle) if last_switch_cycle is not None else None
            detail_rows.append(
                {
                    "seed": seed,
                    "jump_cycle": jump_cycle,
                    "jump_type": _jump_type(ev),
                    "jump_gain": float(ev.get("gain", 0.0) or 0.0),
                    "last_dominance_change_cycle": last_switch_cycle,
                    "switch_to_jump_delay": delay,
                    "delay_bin": _delay_bin(delay),
                }
            )

    bins = ["0", "1", "2", "3", "4", "5+", "NO_SWITCH"]
    types = ["C_TO_M", "D_TO_M", "C_AND_D_TO_M", "OTHER"]
    summary_rows: List[Dict[str, Any]] = []
    for jt in types:
        for b in bins:
            count = sum(1 for r in detail_rows if r["jump_type"] == jt and r["delay_bin"] == b)
            summary_rows.append({"jump_type": jt, "delay_bin": b, "count": count})

    out_csv = Path(output_csv)
    out_html = Path(output_html)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "jump_type",
                "delay_bin",
                "count",
            ],
        )
        writer.writeheader()
        for row in summary_rows:
            writer.writerow(row)
    details_csv = out_csv.with_name(out_csv.stem + "_details.csv")
    with details_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "seed",
                "jump_cycle",
                "jump_type",
                "jump_gain",
                "last_dominance_change_cycle",
                "switch_to_jump_delay",
                "delay_bin",
            ],
        )
        writer.writeheader()
        for row in detail_rows:
            writer.writerow(row)
    out_html.write_text(_render_html(summary_rows, len(detail_rows)), encoding="utf-8")
    return {
        "jump_count": len(detail_rows),
        "summary_csv": str(out_csv),
        "details_csv": str(details_csv),
        "html": str(out_html),
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build Switch->Jump delay histogram")
    p.add_argument("--benchmark-dir", required=True)
    p.add_argument("--output-csv", default="no_stall/research/sandbox_breaker/switch_jump_delay_histogram_v01.csv")
    p.add_argument("--output-html", default="no_stall/research/sandbox_breaker/switch_jump_delay_histogram_v01.html")
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = build_switch_jump_delay_histogram_v01(
        benchmark_dir=args.benchmark_dir,
        output_csv=args.output_csv,
        output_html=args.output_html,
    )
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
