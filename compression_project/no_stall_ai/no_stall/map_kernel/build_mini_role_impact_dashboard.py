from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return obj if isinstance(obj, dict) else {}


def _union_modes(heatmap: Dict[str, Dict[str, Any]]) -> List[str]:
    modes = set()
    for row in heatmap.values():
        if not isinstance(row, dict):
            continue
        for k in row.keys():
            modes.add(str(k))
    out = sorted(modes)
    return out or ["unknown"]


def _render_heatmap_table(heatmap: Dict[str, Dict[str, Any]]) -> str:
    roles = list(heatmap.keys()) or ["unknown"]
    modes = _union_modes(heatmap)

    max_v = 1.0
    for r in roles:
        row = heatmap.get(r, {})
        if not isinstance(row, dict):
            continue
        for c in modes:
            max_v = max(max_v, _safe_float(row.get(c), 0.0))

    head = "".join(f"<th>{m}</th>" for m in modes)
    body_rows: List[str] = []
    for r in roles:
        row = heatmap.get(r, {})
        if not isinstance(row, dict):
            row = {}
        cells = []
        for c in modes:
            v = _safe_float(row.get(c), 0.0)
            alpha = 0.08 + 0.82 * (v / max_v)
            bg = f"rgba(31,91,143,{alpha:.3f})"
            fg = "#fff" if (v / max_v) > 0.5 else "#1d2128"
            text = f"{v:.0f}" if abs(v - int(v)) < 1e-9 else f"{v:.2f}"
            cells.append(f'<td style="background:{bg};color:{fg};text-align:center">{text}</td>')
        body_rows.append(f"<tr><th>{r}</th>{''.join(cells)}</tr>")
    return f"<table><thead><tr><th>role \\ mode</th>{head}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def build_mini_role_impact_dashboard(
    *,
    data_json: Path | None = None,
    adjustments_json: Path | None = None,
    output_html: Path | None = None,
) -> Path:
    data_path = data_json or Path("no_stall/map_kernel/mini_role_impact_data.json")
    adj_path = adjustments_json or Path("no_stall/map_kernel/kernel_role_weight_adjustments.json")
    out_html = output_html or Path("no_stall/map_kernel/mini_role_impact_dashboard.html")
    out_html.parent.mkdir(parents=True, exist_ok=True)

    data = _read_json(data_path)
    adjustments = _read_json(adj_path)
    role_mode = data.get("role_kernel_mode_heatmap", {}) if isinstance(data.get("role_kernel_mode_heatmap"), dict) else {}
    role_law = data.get("role_law_weight_heatmap", {}) if isinstance(data.get("role_law_weight_heatmap"), dict) else {}
    role_summary = data.get("role_summary", {}) if isinstance(data.get("role_summary"), dict) else {}
    contributors = data.get("top_contributors", [])
    if not isinstance(contributors, list):
        contributors = []
    total_records = int(_safe_float(data.get("total_records"), 0))

    mode_table = _render_heatmap_table(role_mode if role_mode else {"unknown": {"unknown": 0}})
    law_table = _render_heatmap_table(role_law if role_law else {"unknown": {"unknown": 0.0}})

    summary_rows = []
    for role, s in role_summary.items():
        if not isinstance(s, dict):
            continue
        summary_rows.append(
            "<tr>"
            f"<td>{role}</td>"
            f"<td>{int(_safe_float(s.get('count'), 0))}</td>"
            f"<td>{_safe_float(s.get('avg_drift'), 0.0):.4f}</td>"
            f"<td>{_safe_float(s.get('match_rate'), 0.0):.4f}</td>"
            "</tr>"
        )
    summary_html = "".join(summary_rows) or "<tr><td colspan='4'>no data</td></tr>"

    top_rows = []
    for r in contributors[:10]:
        if not isinstance(r, dict):
            continue
        top_rows.append(
            "<tr>"
            f"<td>{r.get('role','')}</td>"
            f"<td>{r.get('law','')}</td>"
            f"<td>{_safe_float(r.get('score'), 0.0):.4f}</td>"
            "</tr>"
        )
    top_html = "".join(top_rows) or "<tr><td colspan='3'>no contributors</td></tr>"

    law_adj = adjustments.get("law_adjustments", {}) if isinstance(adjustments.get("law_adjustments"), dict) else {}
    preview = adjustments.get("preview_law_weights", {}) if isinstance(adjustments.get("preview_law_weights"), dict) else {}
    ratio = adjustments.get("role_ratios", {}) if isinstance(adjustments.get("role_ratios"), dict) else {}

    role_ratio_rows = []
    for role in ("explorer", "stabilizer", "evaluator"):
        role_ratio_rows.append(
            f"<tr><td>{role}</td><td>{_safe_float(ratio.get(role),0.0):.4f}</td></tr>"
        )
    role_ratio_html = "".join(role_ratio_rows) or "<tr><td colspan='2'>no ratio</td></tr>"

    adj_rows = []
    for law, delta in law_adj.items():
        adj_rows.append(
            "<tr>"
            f"<td>{law}</td>"
            f"<td>{_safe_float(delta,0.0):+.4f}</td>"
            f"<td>{_safe_float(preview.get(law),0.0):.4f}</td>"
            "</tr>"
        )
    adj_html = "".join(adj_rows) or "<tr><td colspan='3'>no adjustment</td></tr>"

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Mini Role Impact Dashboard</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}}
.card{{border:1px solid #d9dfe8;border-radius:8px;padding:8px 10px;min-width:180px;background:#fff}}
.v{{font-size:20px;font-weight:700}}
table{{border-collapse:collapse;width:100%;margin-top:10px}}
th,td{{border:1px solid #ddd;padding:6px 8px;font-size:12px;text-align:left}}
th{{background:#f3f3f3}}
</style></head><body>
<h2>Mini Role Impact Dashboard</h2>
<div class="kpi">
  <div class="card"><div>total_records</div><div class="v">{total_records}</div></div>
</div>
<h3>Role × Kernel Mode Heatmap</h3>
{mode_table}
<h3>Role × Kernel Law Weight Heatmap</h3>
{law_table}
<h3>Role Summary</h3>
<table><thead><tr><th>role</th><th>count</th><th>avg_drift</th><th>match_rate</th></tr></thead><tbody>{summary_html}</tbody></table>
<h3>Top Contributors</h3>
<table><thead><tr><th>role</th><th>law</th><th>score</th></tr></thead><tbody>{top_html}</tbody></table>
<h3>B4 Role-Weighted Law Adjustments (Preview)</h3>
<table><thead><tr><th>role</th><th>ratio</th></tr></thead><tbody>{role_ratio_html}</tbody></table>
<table><thead><tr><th>law</th><th>delta</th><th>preview_weight</th></tr></thead><tbody>{adj_html}</tbody></table>
</body></html>"""
    out_html.write_text(html, encoding="utf-8")
    return out_html


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--data-json", default="no_stall/map_kernel/mini_role_impact_data.json")
    p.add_argument("--adjustments-json", default="no_stall/map_kernel/kernel_role_weight_adjustments.json")
    p.add_argument("--output-html", default="no_stall/map_kernel/mini_role_impact_dashboard.html")
    args = p.parse_args()
    out = build_mini_role_impact_dashboard(
        data_json=Path(args.data_json),
        adjustments_json=Path(args.adjustments_json),
        output_html=Path(args.output_html),
    )
    print(f"mini_role_impact_dashboard={out}")


if __name__ == "__main__":
    main()
