"""Build Rule Candidate v1 report from reasoner learning logs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

try:
    from no_stall_ai.no_stall.research.rule_candidate_engine import build_rule_candidates
except ImportError:
    from no_stall.research.rule_candidate_engine import build_rule_candidates


def _render_html(payload: Dict[str, Any]) -> str:
    rules: List[Dict[str, Any]] = payload.get("rules", [])
    top = rules[:15]
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Rule Candidates v1</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f6f8fb; color:#111827; }}
    .wrap {{ max-width:1200px; margin:18px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d9e0ea; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:10px; }}
    @media (min-width:900px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    table {{ width:100%; border-collapse: collapse; font-size:13px; }}
    th, td {{ border-bottom:1px solid #e5e7eb; padding:8px 6px; text-align:left; }}
    th {{ background:#f8fafc; }}
    .chart {{ width:100%; min-height:230px; border:1px solid #e5e7eb; border-radius:8px; background:#fcfdff; }}
    .muted {{ color:#6b7280; font-size:12px; }}
    code {{ background:#eef2f7; padding:1px 4px; border-radius:4px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Rule Candidates v1</h2>
      <div>generated_utc: {payload.get("generated_utc", "")}</div>
      <div class="muted">period_days={payload.get("period_days", 0)} / failure_to_success={payload.get("total_failure_to_success", 0)} / rule_count={payload.get("rule_count", 0)} / source_success={payload.get("rule_source_success_rate", 0.0)}</div>
    </div>
    <div class="grid">
      <div class="card"><div class="muted">Total Reasoner Records</div><div style="font-size:20px;font-weight:700;">{payload.get("total_reasoner_records", 0)}</div></div>
      <div class="card"><div class="muted">Runs With Retry</div><div style="font-size:20px;font-weight:700;">{payload.get("total_runs_with_retry", 0)}</div></div>
      <div class="card"><div class="muted">Failure → Success Samples</div><div style="font-size:20px;font-weight:700;">{payload.get("total_failure_to_success", 0)}</div></div>
      <div class="card"><div class="muted">Rule Count</div><div style="font-size:20px;font-weight:700;">{payload.get("rule_count", 0)}</div></div>
    </div>
    <div class="grid">
      <div class="card"><h3>Support / Confidence</h3><div id="rule_support_chart" class="chart"></div></div>
      <div class="card"><h3>Impact Core Score</h3><div id="rule_impact_chart" class="chart"></div></div>
      <div class="card"><h3>Weight Evolution</h3><div id="rule_weight_chart" class="chart"></div></div>
    </div>
    <div class="card">
      <h3>Top Rules</h3>
      <table>
        <thead>
          <tr>
            <th>name</th><th>condition</th><th>policy</th><th>support</th><th>confidence</th><th>lift</th><th>impact_core</th><th>impact_drift</th><th>weight</th><th>weight_next</th><th>policy_score</th><th>sample</th>
          </tr>
        </thead>
        <tbody>
          {"".join(
            f"<tr><td>{r.get('name')}</td><td>{(r.get('condition') or {}).get('rule_hit')}</td><td>{r.get('recommended_policy')}</td><td>{r.get('support')}</td><td>{r.get('confidence')}</td><td>{r.get('lift')}</td><td>{r.get('impact_core_score')}</td><td>{r.get('impact_drift_reduction')}</td><td>{r.get('weight')}</td><td>{r.get('weight_next')}</td><td>{r.get('policy_score')}</td><td>{r.get('sample_size')}</td></tr>"
            for r in top
          )}
        </tbody>
      </table>
    </div>
    <div class="card">
      <h3>Raw JSON Snapshot</h3>
      <pre><code>{json.dumps(payload, ensure_ascii=False, indent=2)}</code></pre>
    </div>
  </div>
  <script>
    const rules = {json.dumps(top, ensure_ascii=False)};

    function esc(s) {{
      return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function renderDualBar(elId, keyA, keyB, maxValue=1.0) {{
      const el = document.getElementById(elId);
      if (!el) return;
      if (!rules.length) {{
        el.innerHTML = '<div class="muted">No rule candidates</div>';
        return;
      }}
      const W = 640, rowH = 24, left = 170, right = 22, top = 16;
      const H = top + rules.length * rowH + 24;
      const rows = rules.map((r, idx) => {{
        const y = top + idx * rowH;
        const a = Number(r[keyA]) || 0;
        const b = Number(r[keyB]) || 0;
        const aw = Math.max(0, Math.min(1, a / maxValue)) * 180;
        const bw = Math.max(0, Math.min(1, b / maxValue)) * 180;
        return `
          <text x="8" y="${{y+14}}" font-size="11" fill="#374151">${{esc(r.name)}}</text>
          <rect x="${{left}}" y="${{y+4}}" width="${{aw}}" height="6" fill="#1f5b8f"></rect>
          <rect x="${{left+190}}" y="${{y+4}}" width="${{bw}}" height="6" fill="#10b981"></rect>
          <text x="${{left+aw+4}}" y="${{y+10}}" font-size="10" fill="#111827">${{a.toFixed(3)}}</text>
          <text x="${{left+190+bw+4}}" y="${{y+10}}" font-size="10" fill="#111827">${{b.toFixed(3)}}</text>
        `;
      }}).join("");
      el.innerHTML = `
        <svg viewBox="0 0 ${{W}} ${{H}}" width="100%" height="${{H}}">
          <rect x="0" y="0" width="${{W}}" height="${{H}}" fill="#fcfdff"></rect>
          <text x="${{left}}" y="12" font-size="11" fill="#1f5b8f">${{esc(keyA)}}</text>
          <text x="${{left+190}}" y="12" font-size="11" fill="#10b981">${{esc(keyB)}}</text>
          ${{rows}}
        </svg>
      `;
    }}

    renderDualBar("rule_support_chart", "support", "confidence", 1.0);
    renderDualBar("rule_impact_chart", "impact_core_score", "impact_drift_reduction", 1.0);
    renderDualBar("rule_weight_chart", "weight", "weight_next", 3.0);
  </script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build NoStall rule candidate report.")
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--date", default=None)
    parser.add_argument("--min-sample", type=int, default=2)
    parser.add_argument("--reasoner-daily-report", default="no_stall/research/reasoner_daily_report.json")
    parser.add_argument("--output-json", default="no_stall/research/rule_candidate_v1.json")
    parser.add_argument("--output-html", default="no_stall/research/rule_candidate_v1.html")
    parser.add_argument("--output-data-json", default="no_stall/research/rule_candidate_v1_data.json")
    args = parser.parse_args()

    out_json = Path(args.output_json)
    payload = build_rule_candidates(
        days=args.days,
        date=args.date,
        min_sample=args.min_sample,
        previous_rule_path=out_json,
        reasoner_daily_report_path=Path(args.reasoner_daily_report),
    )

    out_html = Path(args.output_html)
    out_data = Path(args.output_data_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_data.parent.mkdir(parents=True, exist_ok=True)

    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_data.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_html.write_text(_render_html(payload), encoding="utf-8")

    print(f"rule_candidate_json={out_json}")
    print(f"rule_candidate_html={out_html}")
    print(f"rule_candidate_data_json={out_data}")


if __name__ == "__main__":
    main()
