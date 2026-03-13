from __future__ import annotations

import argparse
import csv
import json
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


def _read_csv(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8", newline="") as fp:
        reader = csv.DictReader(fp)
        for row in reader:
            rows.append(dict(row))
    return rows


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return float(sum(values) / len(values))


def _render_html(points: List[Dict[str, Any]], summary: Dict[str, Any]) -> str:
    data = json.dumps(points, ensure_ascii=False)
    meta = json.dumps(summary, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ja">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Sandbox Breaker Jump Scatter v01</title>
  <style>
    body {{ font-family: "Segoe UI", Arial, sans-serif; margin: 20px; color: #222; }}
    .wrap {{ max-width: 1000px; }}
    .meta {{ font-size: 13px; color: #666; margin-bottom: 10px; }}
    canvas {{ width: 100%; height: 460px; border: 1px solid #ddd; background: #fff; }}
    .legend {{ display: flex; gap: 16px; margin-top: 8px; font-size: 13px; }}
    .dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 6px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <h2>Jump Precursor Scatter</h2>
    <div class="meta" id="meta"></div>
    <canvas id="chart" width="1000" height="460"></canvas>
    <div class="legend">
      <span><span class="dot" style="background:#1f77b4"></span>C_TO_M</span>
      <span><span class="dot" style="background:#d62728"></span>D_TO_M</span>
      <span><span class="dot" style="background:#9467bd"></span>C_AND_D_TO_M</span>
      <span><span class="dot" style="background:#7f7f7f"></span>OTHER</span>
    </div>
  </div>
  <script>
    const POINTS = {data};
    const META = {meta};
    const canvas = document.getElementById("chart");
    const ctx = canvas.getContext("2d");
    const L = 52, R = 16, T = 16, B = 36;
    const W = canvas.width, H = canvas.height;
    const pw = W - L - R, ph = H - T - B;
    const xs = POINTS.map(p => Number(p.jump_cycle || 0));
    const ys = POINTS.map(p => Number(p.prev_entropy_t1 || 0));
    const xMin = Math.min(1, ...xs, 1);
    const xMax = Math.max(1, ...xs, 1);
    const yMin = Math.min(0, ...ys, 0);
    const yMax = Math.max(1e-6, ...ys, 1.0);
    const colors = {{
      C_TO_M: "#1f77b4",
      D_TO_M: "#d62728",
      C_AND_D_TO_M: "#9467bd",
      OTHER: "#7f7f7f",
    }};
    function px(x) {{
      const d = Math.max(1e-9, xMax - xMin);
      return L + ((Number(x) - xMin) / d) * pw;
    }}
    function py(y) {{
      const d = Math.max(1e-9, yMax - yMin);
      return T + (1 - ((Number(y) - yMin) / d)) * ph;
    }}
    function drawAxes() {{
      ctx.strokeStyle = "#bbb";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(L, T);
      ctx.lineTo(L, H - B);
      ctx.lineTo(W - R, H - B);
      ctx.stroke();
      ctx.fillStyle = "#666";
      ctx.font = "12px Segoe UI";
      for (let i = 0; i < 5; i++) {{
        const yy = T + (ph * i / 4);
        const v = (yMax - ((yMax - yMin) * i / 4)).toFixed(3);
        ctx.fillText(v, 8, yy + 4);
      }}
      for (let i = 0; i < 6; i++) {{
        const xx = L + (pw * i / 5);
        const v = (xMin + ((xMax - xMin) * i / 5)).toFixed(1);
        ctx.fillText(v, xx - 8, H - 12);
      }}
      ctx.fillText("jump_cycle", W / 2 - 24, H - 4);
      ctx.save();
      ctx.translate(12, H / 2 + 24);
      ctx.rotate(-Math.PI / 2);
      ctx.fillText("prev_entropy_t1", 0, 0);
      ctx.restore();
    }}
    function drawPoints() {{
      for (const p of POINTS) {{
        const type = String(p.jump_type || "OTHER");
        ctx.fillStyle = colors[type] || colors.OTHER;
        ctx.beginPath();
        ctx.arc(px(p.jump_cycle), py(p.prev_entropy_t1), 4, 0, Math.PI * 2);
        ctx.fill();
      }}
    }}
    drawAxes();
    drawPoints();
    document.getElementById("meta").textContent =
      `points=${{POINTS.length}}, C_TO_M=${{META.counts.C_TO_M || 0}}, D_TO_M=${{META.counts.D_TO_M || 0}}`;
  </script>
</body>
</html>
"""


def build_sandbox_breaker_jump_scatter_v01(
    *,
    precursor_csv: str,
    output_csv: str,
    output_html: str,
) -> Dict[str, Any]:
    rows = _read_csv(Path(precursor_csv))
    points: List[Dict[str, Any]] = []
    counts = {"C_TO_M": 0, "D_TO_M": 0, "C_AND_D_TO_M": 0, "OTHER": 0}
    for row in rows:
        jt = str(row.get("jump_type", "OTHER")).strip() or "OTHER"
        counts[jt] = counts.get(jt, 0) + 1
        points.append(
            {
                "seed": str(row.get("seed", "")),
                "jump_cycle": _safe_int(row.get("jump_cycle", 0), 0),
                "jump_type": jt,
                "jump_gain": _safe_float(row.get("jump_gain", 0.0), 0.0),
                "prev_entropy_t1": _safe_float(row.get("prev_entropy_t1", 0.0), 0.0),
                "prev_entropy_t2": _safe_float(row.get("prev_entropy_t2", 0.0), 0.0),
                "prev_destruction_count_t1": _safe_int(row.get("prev_destruction_count_t1", 0), 0),
                "prev_dominance_change_recent": str(row.get("prev_dominance_change_recent", "")).lower() == "true",
                "prev_settling_window_active_t1": str(row.get("prev_settling_window_active_t1", "")).lower() == "true",
            }
        )

    summary = {
        "point_count": len(points),
        "counts": counts,
        "mean_jump_cycle_by_type": {},
        "mean_prev_entropy_t1_by_type": {},
    }
    for jt in counts.keys():
        subset = [p for p in points if p["jump_type"] == jt]
        summary["mean_jump_cycle_by_type"][jt] = round(_mean([p["jump_cycle"] for p in subset]), 6)
        summary["mean_prev_entropy_t1_by_type"][jt] = round(_mean([p["prev_entropy_t1"] for p in subset]), 6)

    out_csv = Path(output_csv)
    out_html = Path(output_html)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "seed",
                "jump_cycle",
                "jump_type",
                "jump_gain",
                "prev_entropy_t1",
                "prev_entropy_t2",
                "prev_destruction_count_t1",
                "prev_dominance_change_recent",
                "prev_settling_window_active_t1",
            ],
        )
        writer.writeheader()
        for p in points:
            writer.writerow(p)
    out_html.write_text(_render_html(points, summary), encoding="utf-8")
    return {
        "point_count": len(points),
        "counts": counts,
        "output_csv": str(out_csv),
        "output_html": str(out_html),
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Build jump precursor scatter")
    p.add_argument("--precursor-csv", required=True)
    p.add_argument("--output-csv", default="no_stall/research/sandbox_breaker/jump_scatter_points_v01.csv")
    p.add_argument("--output-html", default="no_stall/research/sandbox_breaker/jump_scatter_v01.html")
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = build_sandbox_breaker_jump_scatter_v01(
        precursor_csv=args.precursor_csv,
        output_csv=args.output_csv,
        output_html=args.output_html,
    )
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
