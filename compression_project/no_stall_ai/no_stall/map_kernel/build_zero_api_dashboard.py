from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def build_zero_api_dashboard(
    *,
    stats_json: Path | None = None,
    output_html: Path | None = None,
) -> Path:
    stats_path = stats_json or Path("no_stall/map_kernel/zero_api_daily_stats.json")
    out_html = output_html or Path("no_stall/map_kernel/zero_api_dashboard.html")
    out_html.parent.mkdir(parents=True, exist_ok=True)

    if stats_path.exists():
        try:
            stats = json.loads(stats_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            stats = {}
    else:
        stats = {}

    if not isinstance(stats, dict):
        stats = {}

    date = str(stats.get("date", ""))
    total = int(_safe_float(stats.get("total"), 0))
    match = int(_safe_float(stats.get("match"), 0))
    match_rate = _safe_float(stats.get("match_rate"), 0.0)
    divergence = stats.get("divergence_patterns", {}) if isinstance(stats.get("divergence_patterns"), dict) else {}
    heatmap = stats.get("divergence_heatmap", {}) if isinstance(stats.get("divergence_heatmap"), dict) else {}
    top_pattern = str(stats.get("top_pattern", ""))
    law = stats.get("kernel_law_weights", {}) if isinstance(stats.get("kernel_law_weights"), dict) else {}
    zsum = stats.get("zero_api_summary", {}) if isinstance(stats.get("zero_api_summary"), dict) else {}
    avg_conf = _safe_float(zsum.get("avg_confidence"), 0.0)
    hi_conf = int(_safe_float(zsum.get("high_confidence_cases"), 0))

    rows = []
    for k, v in sorted(divergence.items(), key=lambda kv: kv[1], reverse=True):
        rows.append(f"<tr><td>{k}</td><td>{int(_safe_float(v, 0))}</td></tr>")
    top3_rows = list(sorted(divergence.items(), key=lambda kv: kv[1], reverse=True)[:3])

    # Build heatmap matrix rows with simple intensity scaling.
    modes = []
    if isinstance(heatmap, dict):
        modes = list(heatmap.keys())
    if not modes:
        modes = ["stabilize", "exploration", "converge", "grow", "continue", "other"]
        heatmap = {r: {c: 0 for c in modes} for r in modes}
    max_count = 1
    for r in modes:
        row = heatmap.get(r, {})
        if isinstance(row, dict):
            for c in modes:
                max_count = max(max_count, int(_safe_float(row.get(c), 0)))

    head_cols = "".join(f"<th>{m}</th>" for m in modes)
    hm_rows = []
    for r in modes:
        cells = []
        row = heatmap.get(r, {}) if isinstance(heatmap.get(r, {}), dict) else {}
        for c in modes:
            val = int(_safe_float(row.get(c), 0))
            alpha = 0.08 + 0.82 * (val / max_count)
            bg = f"rgba(31,91,143,{alpha:.3f})"
            fg = "#fff" if val / max_count > 0.5 else "#1d2128"
            cells.append(f'<td style="background:{bg};color:{fg};text-align:center">{val}</td>')
        hm_rows.append(f"<tr><th>{r}</th>{''.join(cells)}</tr>")

    top3_html = "".join(f"<li>{k}: {int(_safe_float(v,0))}</li>" for k, v in top3_rows) or "<li>no divergence</li>"

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Zero-API Dashboard</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}}
.card{{border:1px solid #d9dfe8;border-radius:8px;padding:8px 10px;min-width:180px;background:#fff}}
.v{{font-size:20px;font-weight:700}}
table{{border-collapse:collapse;width:100%;margin-top:10px}}
th,td{{border:1px solid #ddd;padding:6px 8px;font-size:12px;text-align:left}}
th{{background:#f3f3f3}}
.bar-wrap{{height:12px;background:#eef2f7;border-radius:999px;overflow:hidden}}
.bar{{height:100%;background:#1f5b8f}}
</style></head><body>
<h2>Kernel Zero-API Dashboard</h2>
<div class="kpi">
  <div class="card"><div>date</div><div class="v">{date}</div></div>
  <div class="card"><div>total</div><div class="v">{total}</div></div>
  <div class="card"><div>match</div><div class="v">{match}</div></div>
  <div class="card"><div>match_rate</div><div class="v">{match_rate:.4f}</div></div>
  <div class="card"><div>avg_confidence</div><div class="v">{avg_conf:.4f}</div></div>
  <div class="card"><div>high_confidence_cases</div><div class="v">{hi_conf}</div></div>
</div>
<div class="card">
  <div><b>Top Divergence Pattern</b>: {top_pattern or "-"}</div>
  <div style="margin-top:8px" class="bar-wrap"><div class="bar" style="width:{max(0.0,min(100.0,match_rate*100.0)):.2f}%"></div></div>
</div>
<h3>Divergence Patterns</h3>
<table>
<thead><tr><th>pattern</th><th>count</th></tr></thead>
<tbody>{''.join(rows) or '<tr><td colspan="2">no divergence</td></tr>'}</tbody>
</table>
<h3>Divergence Heatmap (Kernel mode × Zero-API mode)</h3>
<table>
<thead><tr><th>kernel \\ zero</th>{head_cols}</tr></thead>
<tbody>{''.join(hm_rows)}</tbody>
</table>
<h3>Top 3 Divergence</h3>
<ul>{top3_html}</ul>
<h3>Kernel Law Weights</h3>
<table>
<thead><tr><th>law</th><th>weight</th></tr></thead>
<tbody>
<tr><td>drift_correction</td><td>{_safe_float(law.get("drift_correction"),0.0):.4f}</td></tr>
<tr><td>consistency</td><td>{_safe_float(law.get("consistency"),0.0):.4f}</td></tr>
<tr><td>mode_selection</td><td>{_safe_float(law.get("mode_selection"),0.0):.4f}</td></tr>
</tbody>
</table>
</body></html>"""
    out_html.write_text(html, encoding="utf-8")
    return out_html


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--stats-json", default="no_stall/map_kernel/zero_api_daily_stats.json")
    p.add_argument("--output-html", default="no_stall/map_kernel/zero_api_dashboard.html")
    args = p.parse_args()
    out = build_zero_api_dashboard(stats_json=Path(args.stats_json), output_html=Path(args.output_html))
    print(f"zero_api_dashboard={out}")


if __name__ == "__main__":
    main()
