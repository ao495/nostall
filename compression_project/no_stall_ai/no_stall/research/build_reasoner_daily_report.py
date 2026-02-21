"""Build standalone Reasoner Daily Report HTML/JSON from reasoner logs."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

from no_stall.minis.reasoner_core.daily_report import generate_daily_report


def _render_html(payload: Dict[str, Any]) -> str:
    report = payload.get("report", {})
    policy_counts = report.get("policy_mode_requested_count", {})
    policy_source_counts = report.get("policy_source_count", {})
    policy_success = report.get("policy_success_rate", {})
    policy_source_success = report.get("policy_source_success_rate", {})
    reason_hits = report.get("reason_for_policy", {})
    core_before = report.get("average_core_score_before")
    core_after = report.get("average_core_score_after")
    core_after_by_source = report.get("average_core_score_after_by_source", {})
    drift_reduction = report.get("drift_reduction_avg")
    chart_data = {
        "core_score": {
            "before": core_before,
            "after": core_after,
        },
        "policy_success_rate": policy_success,
        "policy_source_count": policy_source_counts,
        "policy_source_success_rate": policy_source_success,
        "policy_counts": policy_counts,
        "drift_reduction_avg": drift_reduction,
        "rule_hits": reason_hits,
        "core_after_by_source": core_after_by_source,
    }
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Reasoner Daily Report</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f7f9fc; color:#1f2937; }}
    .wrap {{ max-width:1100px; margin:18px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dee9; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:10px; }}
    @media (min-width:880px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    .k {{ color:#4b5563; font-size:13px; }}
    .v {{ font-size:20px; font-weight:700; margin-top:4px; }}
    code {{ background:#eef2f7; padding:1px 4px; border-radius:4px; }}
    .chart {{ width:100%; min-height:230px; border:1px solid #e5e7eb; border-radius:8px; background:#fcfdff; }}
    .chart-title {{ margin:0 0 8px; font-size:15px; color:#111827; }}
    .muted {{ color:#6b7280; font-size:12px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Reasoner Daily Report</h2>
      <div>generated_utc: {payload.get("generated_utc", "")}</div>
    </div>
    <div class="grid">
      <div class="card"><div class="k">Total Runs</div><div class="v">{report.get("total_runs", 0)}</div></div>
      <div class="card"><div class="k">Retry Triggered Runs</div><div class="v">{report.get("retry_triggered_runs", 0)}</div></div>
      <div class="card"><div class="k">Avg CoreScore Before / After</div><div class="v">{report.get("average_core_score_before")} / {report.get("average_core_score_after")}</div></div>
      <div class="card"><div class="k">Failure→Success Rate</div><div class="v">{report.get("failure_to_success_rate", 0.0):.4f}</div></div>
      <div class="card"><div class="k">Drift Reduction Avg</div><div class="v">{report.get("drift_reduction_avg")}</div></div>
      <div class="card"><div class="k">Policy Source</div><div class="v">{"/".join(policy_source_counts.keys()) if policy_source_counts else "n/a"}</div></div>
    </div>
    <div class="grid">
      <div class="card">
        <h3 class="chart-title">Core Score Before / After</h3>
        <div id="core_score_chart" class="chart"></div>
      </div>
      <div class="card">
        <h3 class="chart-title">Policy Success Rate</h3>
        <div id="policy_success_chart" class="chart"></div>
      </div>
      <div class="card">
        <h3 class="chart-title">Drift Reduction</h3>
        <div id="drift_chart" class="chart"></div>
      </div>
      <div class="card">
        <h3 class="chart-title">Policy Source Distribution</h3>
        <div id="policy_source_chart" class="chart"></div>
      </div>
      <div class="card">
        <h3 class="chart-title">Rule Hits</h3>
        <div id="rule_hits_chart" class="chart"></div>
      </div>
    </div>
    <div class="card">
      <h3>Policy Counts</h3>
      <pre><code>{json.dumps(policy_counts, ensure_ascii=False, indent=2)}</code></pre>
    </div>
    <div class="card">
      <h3>Policy Success Rate</h3>
      <pre><code>{json.dumps(policy_success, ensure_ascii=False, indent=2)}</code></pre>
    </div>
    <div class="card">
      <h3>Policy Source Success Rate</h3>
      <pre><code>{json.dumps(policy_source_success, ensure_ascii=False, indent=2)}</code></pre>
    </div>
    <div class="card">
      <h3>Core Score After by Source</h3>
      <pre><code>{json.dumps(core_after_by_source, ensure_ascii=False, indent=2)}</code></pre>
    </div>
    <div class="card">
      <h3>Rule Hits</h3>
      <pre><code>{json.dumps(reason_hits, ensure_ascii=False, indent=2)}</code></pre>
    </div>
  </div>
  <script>
    const D = {json.dumps(chart_data, ensure_ascii=False)};

    function clamp01(v) {{
      const n = Number(v);
      if (!Number.isFinite(n)) return 0;
      return Math.max(0, Math.min(1, n));
    }}

    function esc(s) {{
      return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}

    function renderTwoBarChart(elId, labels, values, maxValue=1.0) {{
      const el = document.getElementById(elId);
      if (!el) return;
      const W = 520, H = 220, pad = 26, gap = 28;
      const barW = 120;
      const usableH = H - pad * 2;
      const x0 = 90;
      const bars = values.map((v, i) => {{
        const vv = Math.max(0, Number(v) || 0);
        const h = Math.round((vv / maxValue) * usableH);
        const x = x0 + i * (barW + gap);
        const y = H - pad - h;
        return `
          <rect x="${{x}}" y="${{y}}" width="${{barW}}" height="${{h}}" fill="${{i===0 ? '#1f5b8f' : '#10b981'}}" rx="6"></rect>
          <text x="${{x + barW/2}}" y="${{H - 8}}" text-anchor="middle" font-size="12" fill="#334155">${{esc(labels[i])}}</text>
          <text x="${{x + barW/2}}" y="${{y - 6}}" text-anchor="middle" font-size="12" fill="#111827">${{vv.toFixed(4)}}</text>
        `;
      }}).join("");
      el.innerHTML = `
        <svg viewBox="0 0 ${{W}} ${{H}}" width="100%" height="220" role="img" aria-label="${{esc(elId)}}">
          <rect x="0" y="0" width="${{W}}" height="${{H}}" fill="#fcfdff"></rect>
          <line x1="${{pad}}" y1="${{H-pad}}" x2="${{W-pad}}" y2="${{H-pad}}" stroke="#94a3b8"></line>
          <line x1="${{pad}}" y1="${{pad}}" x2="${{pad}}" y2="${{H-pad}}" stroke="#94a3b8"></line>
          ${{bars}}
        </svg>
      `;
    }}

    function renderBarListChart(elId, obj, valueFmt="count") {{
      const el = document.getElementById(elId);
      if (!el) return;
      const entries = Object.entries(obj || {{}});
      if (!entries.length) {{
        el.innerHTML = `<div class="muted">No data</div>`;
        return;
      }}
      const sorted = entries.sort((a,b)=>Number(b[1]) - Number(a[1])).slice(0, 12);
      const maxV = Math.max(...sorted.map(([,v]) => Number(v) || 0), 1);
      const bars = sorted.map(([k,v]) => {{
        const n = Number(v) || 0;
        const w = Math.round((n / maxV) * 100);
        const text = valueFmt === "ratio" ? n.toFixed(3) : String(n);
        return `
          <div style="margin:8px 0;">
            <div style="display:flex;justify-content:space-between;font-size:12px;">
              <span>${{esc(k)}}</span><span>${{text}}</span>
            </div>
            <div style="background:#e5e7eb;border-radius:6px;height:10px;overflow:hidden;">
              <div style="width:${{w}}%;background:#1f5b8f;height:10px;"></div>
            </div>
          </div>
        `;
      }}).join("");
      el.innerHTML = `<div style="padding:10px;">${{bars}}</div>`;
    }}

    const before = Number(D.core_score?.before);
    const after = Number(D.core_score?.after);
    if (Number.isFinite(before) && Number.isFinite(after)) {{
      renderTwoBarChart("core_score_chart", ["before", "after"], [before, after], 1.0);
    }} else {{
      document.getElementById("core_score_chart").innerHTML = `<div class="muted">No core score data</div>`;
    }}

    renderBarListChart("policy_success_chart", D.policy_success_rate, "ratio");
    renderBarListChart("policy_source_chart", D.policy_source_count, "count");
    renderBarListChart("rule_hits_chart", D.rule_hits, "count");

    const driftEl = document.getElementById("drift_chart");
    const drift = Number(D.drift_reduction_avg);
    if (driftEl) {{
      if (Number.isFinite(drift)) {{
        const v = clamp01(drift);
        renderTwoBarChart("drift_chart", ["drift_reduction"], [v], 1.0);
      }} else {{
        driftEl.innerHTML = `<div class="muted">No drift data</div>`;
      }}
    }}
  </script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build NoStall reasoner daily report.")
    parser.add_argument("--days", type=int, default=1)
    parser.add_argument("--date", default=None)
    parser.add_argument("--output-json", default="no_stall/research/reasoner_daily_report.json")
    parser.add_argument("--output-html", default="no_stall/research/reasoner_daily_report.html")
    parser.add_argument("--output-data-json", default="no_stall/research/reasoner_daily_report_data.json")
    args = parser.parse_args()

    report = generate_daily_report(date=args.date, days=args.days)
    payload: Dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "report": report,
    }

    out_json = Path(args.output_json)
    out_html = Path(args.output_html)
    out_data = Path(args.output_data_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_data.parent.mkdir(parents=True, exist_ok=True)

    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_data.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_html.write_text(_render_html(payload), encoding="utf-8")

    print(f"reasoner_daily_report_json={out_json}")
    print(f"reasoner_daily_report_html={out_html}")
    print(f"reasoner_daily_report_data_json={out_data}")


if __name__ == "__main__":
    main()
