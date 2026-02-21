from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict


DEFAULT_STATS_JSON = Path("no_stall/map_kernel/kernel_longitudinal_stats.json")
DEFAULT_OUTPUT_HTML = Path("no_stall/map_kernel/kernel_longitudinal_dashboard.html")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _last(values: list[float]) -> float:
    if not values:
        return 0.0
    try:
        return float(values[-1])
    except (TypeError, ValueError):
        return 0.0


def _insight(stats: Dict[str, Any]) -> str:
    match = stats.get("zero_api_match_rate", [])
    drift_m = (stats.get("drift") or {}).get("median", [])
    applied = (stats.get("revision") or {}).get("applied", [])
    m = _last(match)
    d = _last(drift_m)
    a = _last(applied)
    if m >= 0.8 and d <= 0.2:
        return "整合性が高く、driftも低位。Kernelは安定成長フェーズです。"
    if d >= 0.35:
        return "driftが高め。revision適用率を抑えてstabilizer寄りで観測を継続してください。"
    if a <= 0.0:
        return "revision適用が停止中。Guard条件と候補品質を再点検すると改善余地があります。"
    return "全体は中庸。match率とrole比率の同時推移を見ながら段階的に最適化するのが有効です。"


def build_kernel_longitudinal_dashboard(
    *,
    stats_json: Path | None = None,
    output_html: Path | None = None,
) -> Path:
    stats_path = stats_json or DEFAULT_STATS_JSON
    out_html = output_html or DEFAULT_OUTPUT_HTML
    out_html.parent.mkdir(parents=True, exist_ok=True)

    stats = _read_json(stats_path)
    insight = _insight(stats)
    dates = stats.get("dates", [])
    dates = dates if isinstance(dates, list) else []
    payload = {
        "dates": dates,
        "law_weights": stats.get("law_weights", {}),
        "zero_api_match_rate": stats.get("zero_api_match_rate", []),
        "drift": stats.get("drift", {}),
        "role_ratios": stats.get("role_ratios", {}),
        "revision": stats.get("revision", {}),
        "attractor_sequence": stats.get("attractor_sequence", []),
    }

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Kernel Evolution Dashboard</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px;background:#f7f9fc;color:#1f2430}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}}
.card{{background:#fff;border:1px solid #dbe3ef;border-radius:10px;padding:10px;min-width:220px}}
.v{{font-size:20px;font-weight:700}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
canvas{{width:100%;height:190px;background:#fff;border:1px solid #e1e7f0;border-radius:8px}}
table{{border-collapse:collapse;width:100%;background:#fff}}
th,td{{border:1px solid #e1e7f0;padding:8px;font-size:12px}}
th{{background:#f1f5fb;text-align:left}}
.tag{{display:inline-block;padding:3px 8px;border-radius:999px;background:#eef3fb;margin-right:6px;margin-bottom:6px}}
</style></head><body>
<h2>Kernel Evolution (C9)</h2>
<div class="kpi">
  <div class="card"><div>history_count</div><div class="v">{int(stats.get("history_count", 0))}</div></div>
  <div class="card"><div>window_days</div><div class="v">{int(stats.get("window_days", 7))}</div></div>
  <div class="card"><div>latest_match_rate</div><div class="v">{_last(stats.get("zero_api_match_rate", [])):.4f}</div></div>
  <div class="card"><div>latest_drift_median</div><div class="v">{_last((stats.get("drift") or {{}}).get("median", [])):.4f}</div></div>
</div>
<div class="card" style="margin-bottom:12px"><b>Kernel Evolution Insight:</b> {insight}</div>

<div class="grid">
  <div><h3>Law Weight Timeline</h3><canvas id="law_chart" width="680" height="190"></canvas></div>
  <div><h3>Zero-API Match Timeline</h3><canvas id="match_chart" width="680" height="190"></canvas></div>
  <div><h3>Drift Median / Variance</h3><canvas id="drift_chart" width="680" height="190"></canvas></div>
  <div><h3>Role Ratio Timeline</h3><canvas id="role_chart" width="680" height="190"></canvas></div>
  <div><h3>Revision Apply / Reject / Hold</h3><canvas id="rev_chart" width="680" height="190"></canvas></div>
  <div>
    <h3>Attractor Sequence</h3>
    <div id="attractor_tags"></div>
    <table><thead><tr><th>date</th><th>attractor</th></tr></thead><tbody id="attractor_rows"></tbody></table>
  </div>
</div>

<script>
const DATA = {json.dumps(payload, ensure_ascii=False)};

function drawLines(canvasId, series, colors) {{
  const c = document.getElementById(canvasId);
  if (!c) return;
  const ctx = c.getContext("2d");
  const w = c.width, h = c.height;
  ctx.clearRect(0,0,w,h);
  const all = [];
  Object.values(series).forEach(v => (v||[]).forEach(x => all.push(Number(x)||0)));
  if (all.length === 0) return;
  const min = Math.min(...all), max = Math.max(...all), span = (max-min)||1;
  const keys = Object.keys(series);
  keys.forEach((k, idx) => {{
    const vals = (series[k]||[]).map(x => Number(x)||0);
    if (vals.length < 1) return;
    const step = vals.length > 1 ? w/(vals.length-1) : w;
    ctx.beginPath();
    ctx.strokeStyle = colors[idx % colors.length];
    ctx.lineWidth = 1.4;
    vals.forEach((v,i) => {{
      const x = i*step;
      const y = h - ((v-min)/span)*h;
      if (i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
    }});
    ctx.stroke();
  }});
}}

drawLines("law_chart", DATA.law_weights || {{}}, ["#1f5b8f","#2e7d32","#c62828"]);
drawLines("match_chart", {{"match_rate": DATA.zero_api_match_rate || []}}, ["#1565c0"]);
drawLines("drift_chart", DATA.drift || {{}}, ["#8e24aa","#ef6c00"]);
drawLines("role_chart", DATA.role_ratios || {{}}, ["#1976d2","#388e3c","#f9a825"]);
drawLines("rev_chart", DATA.revision || {{}}, ["#2e7d32","#c62828","#6d4c41"]);

const dates = DATA.dates || [];
const attr = DATA.attractor_sequence || [];
const tags = document.getElementById("attractor_tags");
const rows = document.getElementById("attractor_rows");
if (tags) {{
  tags.innerHTML = attr.map(a => `<span class="tag">${{a}}</span>`).join("");
}}
if (rows) {{
  rows.innerHTML = dates.map((d, i) => `<tr><td>${{d}}</td><td>${{attr[i] || ""}}</td></tr>`).join("");
}}
</script>
</body></html>"""

    out_html.write_text(html, encoding="utf-8")
    return out_html


def main() -> None:
    p = argparse.ArgumentParser(description="Build C9 kernel longitudinal dashboard.")
    p.add_argument("--stats-json", default=str(DEFAULT_STATS_JSON))
    p.add_argument("--output-html", default=str(DEFAULT_OUTPUT_HTML))
    args = p.parse_args()
    out = build_kernel_longitudinal_dashboard(
        stats_json=Path(args.stats_json),
        output_html=Path(args.output_html),
    )
    print(f"kernel_longitudinal_dashboard={out}")


if __name__ == "__main__":
    main()
