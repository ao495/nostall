# no_stall_ai/no_stall/dashboard/html_reporter.py
"""
HTMLレポート生成 - 単一HTMLファイル生成
"""
from __future__ import annotations

import pathlib
from datetime import datetime
from typing import Optional

from .data_loader import build_dashboard_metrics, DashboardMetrics, BASE_DIR

TEMPLATE_PATH = pathlib.Path(__file__).resolve().parent / "templates" / "dashboard.html"
DEFAULT_OUTPUT = BASE_DIR / "reports" / "dashboard_report.html"


def _ensure_reports_dir(path: pathlib.Path) -> None:
    """レポートディレクトリを確保"""
    path.parent.mkdir(parents=True, exist_ok=True)


def render_html(metrics: DashboardMetrics) -> str:
    """メトリクスからHTMLを生成"""
    if TEMPLATE_PATH.exists():
        template = TEMPLATE_PATH.read_text(encoding="utf-8")
    else:
        # フォールバックの超簡易テンプレ
        template = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NoStall Dashboard</title>
<style>
body { font-family: system-ui, -apple-system, sans-serif; margin: 2rem; background: #f5f5f5; }
.container { max-width: 1200px; margin: 0 auto; background: white; padding: 2rem; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
h1 { color: #333; margin-bottom: 0.5rem; }
h2 { color: #555; margin-top: 2rem; margin-bottom: 0.5rem; border-bottom: 2px solid #eee; padding-bottom: 0.5rem; }
p { margin: 0.5rem 0; }
table { border-collapse: collapse; margin: 1rem 0; width: 100%; }
th, td { border: 1px solid #ddd; padding: 8px 12px; font-size: 0.9rem; text-align: left; }
th { background: #f4f4f4; font-weight: 600; }
tr:nth-child(even) { background: #fafafa; }
.badge { display: inline-block; padding: 4px 8px; border-radius: 4px; font-size: 0.85rem; font-weight: 500; }
.badge-ok { background: #e3f9e5; color: #1a7f37; }
.badge-warning { background: #fff4e5; color: #ad5f00; }
.badge-error { background: #fde8e8; color: #c62828; }
.badge-unknown { background: #e0e0e0; color: #555; }
.section { margin-bottom: 2rem; }
small { color: #777; }
.metric-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin: 1rem 0; }
.metric-card { background: #f8f9fa; padding: 1rem; border-radius: 4px; }
.metric-label { font-size: 0.85rem; color: #666; margin-bottom: 0.25rem; }
.metric-value { font-size: 1.5rem; font-weight: 600; color: #333; }
</style>
</head>
<body>
<div class="container">
<h1>🚀 NoStall Cluster Dashboard</h1>
<p><small>Generated at: {{generated_at}}</small></p>

<div class="section">
  <h2>Cluster Health</h2>
  <p>Status: <span class="badge badge-{{health_status_class}}">{{health_status}}</span></p>
  <p>Last SelfTest: {{last_selftest}}</p>
  {{last_errors_section}}
  {{last_warnings_section}}
</div>

<div class="section">
  <h2>Pipeline Summary</h2>
  <div class="metric-grid">
    <div class="metric-card">
      <div class="metric-label">Total Requests</div>
      <div class="metric-value">{{total_requests}}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Success Rate</div>
      <div class="metric-value">{{success_rate}}%</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Avg Latency</div>
      <div class="metric-value">{{avg_latency_ms}} ms</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Avg Drift Score</div>
      <div class="metric-value">{{avg_drift_score}}</div>
    </div>
  </div>
</div>

<div class="section">
  <h2>Roles Usage</h2>
  <table>
    <tr><th>Role</th><th>Calls</th></tr>
    {{roles_rows}}
  </table>
</div>

<div class="section">
  <h2>Clarify by Depth</h2>
  <table>
    <tr><th>Depth</th><th>Calls</th><th>Avg Latency (ms)</th><th>Avg Drift</th></tr>
    {{clarify_rows}}
  </table>
</div>

<div class="section">
  <h2>Mini Stats</h2>
  <table>
    <tr><th>Mini ID</th><th>Calls</th><th>Errors</th><th>Avg Latency (ms)</th><th>Last Used</th></tr>
    {{mini_rows}}
  </table>
</div>

</div>
</body>
</html>"""

    data = metrics.as_dict()
    health = data["cluster_health"]
    status = (health.get("status") or "unknown").lower()
    if status == "ok":
        health_class = "ok"
    elif status == "warning":
        health_class = "warning"
    elif status == "error":
        health_class = "error"
    else:
        health_class = "unknown"

    def esc(s: Optional[str]) -> str:
        if s is None:
            return ""
        return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    roles_rows = ""
    for r, c in sorted(data["roles"].items(), key=lambda x: x[0]):
        roles_rows += f"<tr><td>{esc(r)}</td><td>{c}</td></tr>\n"
    if not roles_rows:
        roles_rows = "<tr><td colspan='2'>No data</td></tr>"

    clarify_rows = ""
    for depth in sorted(data["clarify_by_depth"].keys(), key=lambda x: int(x) if x.isdigit() else 999):
        s = data["clarify_by_depth"][depth]
        clarify_rows += (
            f"<tr><td>{esc(depth)}</td>"
            f"<td>{s['calls']}</td>"
            f"<td>{s['avg_latency_ms']}</td>"
            f"<td>{s['avg_drift'] if s['avg_drift'] is not None else 'N/A'}</td></tr>\n"
        )
    if not clarify_rows:
        clarify_rows = "<tr><td colspan='4'>No data</td></tr>"

    mini_rows = ""
    # 呼び出し数でソート
    sorted_minis = sorted(data["mini_stats"].items(), key=lambda x: x[1]["calls"], reverse=True)
    for mid, s in sorted_minis:
        mini_rows += (
            f"<tr><td>{esc(mid)}</td>"
            f"<td>{s['calls']}</td>"
            f"<td>{s['errors']}</td>"
            f"<td>{s['avg_latency_ms']}</td>"
            f"<td>{esc(s['last_used'] or '')}</td></tr>\n"
        )
    if not mini_rows:
        mini_rows = "<tr><td colspan='5'>No data</td></tr>"

    # エラーと警告のリストをHTMLに変換
    errors_section = ""
    if health.get("last_errors"):
        errors_list = "\n".join([f"<li>{esc(e)}</li>" for e in health["last_errors"][:10]])
        errors_section = f'<div style="margin-top: 1rem;"><strong>Last Errors:</strong><ul style="color: #c62828;">{errors_list}</ul></div>'
    
    warnings_section = ""
    if health.get("last_warnings"):
        warnings_list = "\n".join([f"<li>{esc(w)}</li>" for w in health["last_warnings"][:10]])
        warnings_section = f'<div style="margin-top: 1rem;"><strong>Last Warnings:</strong><ul style="color: #ad5f00;">{warnings_list}</ul></div>'

    html = (
        template.replace("{{generated_at}}", esc(data["generated_at"]))
        .replace("{{health_status}}", esc(health.get("status") or "unknown"))
        .replace("{{health_status_class}}", health_class)
        .replace("{{last_selftest}}", esc(health.get("last_selftest") or "N/A"))
        .replace("{{last_errors_section}}", errors_section)
        .replace("{{last_warnings_section}}", warnings_section)
        .replace("{{total_requests}}", str(data["total_requests"]))
        .replace("{{success_rate}}", f"{data['success_rate'] * 100:.1f}")
        .replace("{{avg_latency_ms}}", f"{data['avg_latency_ms']:.2f}")
        .replace(
            "{{avg_drift_score}}",
            "N/A" if data["avg_drift_score"] is None else f"{data['avg_drift_score']:.3f}",
        )
        .replace("{{roles_rows}}", roles_rows)
        .replace("{{clarify_rows}}", clarify_rows)
        .replace("{{mini_rows}}", mini_rows)
    )
    return html


def generate_html_report(output_path: Optional[pathlib.Path] = None) -> pathlib.Path:
    """HTMLレポートを生成してファイルに保存"""
    metrics = build_dashboard_metrics()
    if output_path is None:
        output_path = DEFAULT_OUTPUT
    _ensure_reports_dir(output_path)
    html = render_html(metrics)
    output_path.write_text(html, encoding="utf-8")
    return output_path

