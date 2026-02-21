from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_CANDIDATES_PATH = Path("no_stall/map_kernel/kernel_revision_candidates.json")
DEFAULT_STATS_PATH = Path("no_stall/map_kernel/zero_api_daily_stats.json")
DEFAULT_DECISION_PATH = Path("no_stall/map_kernel/kernel_revision_decision.json")
DEFAULT_APPLY_RESULT_PATH = Path("no_stall/map_kernel/kernel_revision_apply_result.json")
DEFAULT_OUTPUT_HTML = Path("no_stall/map_kernel/kernel_revision_dashboard.html")


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _fmt_signed(v: float) -> str:
    if v > 0:
        return f"+{v:.4f}"
    return f"{v:.4f}"


def build_kernel_revision_dashboard(
    *,
    candidates_json: Path | None = None,
    stats_json: Path | None = None,
    decision_json: Path | None = None,
    apply_result_json: Path | None = None,
    output_html: Path | None = None,
) -> Path:
    cand = _read_json(candidates_json or DEFAULT_CANDIDATES_PATH)
    stats = _read_json(stats_json or DEFAULT_STATS_PATH)
    decision = _read_json(decision_json or DEFAULT_DECISION_PATH)
    apply_result = _read_json(apply_result_json or DEFAULT_APPLY_RESULT_PATH)
    out = output_html or DEFAULT_OUTPUT_HTML
    out.parent.mkdir(parents=True, exist_ok=True)

    date = str(cand.get("date", ""))
    law_adj = cand.get("law_adjustments", {})
    law_adj = law_adj if isinstance(law_adj, dict) else {}
    role_adj = cand.get("role_adjustments", {})
    role_adj = role_adj if isinstance(role_adj, dict) else {}
    fused_adj = cand.get("fused_adjustments", {})
    fused_adj = fused_adj if isinstance(fused_adj, dict) else {}
    fusion_meta = cand.get("fusion_metadata", {})
    fusion_meta = fusion_meta if isinstance(fusion_meta, dict) else {}
    rule_adj = cand.get("rule_adjustments", [])
    rule_adj = rule_adj if isinstance(rule_adj, list) else []
    div_sig = cand.get("divergence_signals", {})
    div_sig = div_sig if isinstance(div_sig, dict) else {}
    ctx = cand.get("context", {})
    ctx = ctx if isinstance(ctx, dict) else {}

    total = _safe_int(ctx.get("total"), _safe_int(stats.get("total"), 0))
    match_rate = _safe_float(ctx.get("match_rate"), _safe_float(stats.get("match_rate"), 0.0))

    def _rows_for_adjustments(adjustments: Dict[str, Any]) -> List[str]:
        rows: List[str] = []
        for k, v in adjustments.items():
            fv = _safe_float(v)
            cls = "pos" if fv > 0 else "neg" if fv < 0 else "neu"
            rows.append(f'<tr><td>{k}</td><td class="{cls}">{_fmt_signed(fv)}</td></tr>')
        return rows

    law_rows = _rows_for_adjustments(law_adj)
    role_rows = _rows_for_adjustments(role_adj)
    fused_rows = _rows_for_adjustments(fused_adj)

    rule_rows: List[str] = []
    for r in rule_adj:
        if not isinstance(r, dict):
            continue
        rid = str(r.get("rule_id", ""))
        change = str(r.get("suggested_change", ""))
        conf = _safe_float(r.get("confidence"), 0.0)
        rule_rows.append(f"<tr><td>{rid}</td><td>{change}</td><td>{conf:.4f}</td></tr>")

    top_kernel = div_sig.get("top_kernel_misfires", [])
    top_kernel = top_kernel if isinstance(top_kernel, list) else []
    top_kernel_html = "".join(f"<li>{str(x)}</li>" for x in top_kernel[:3]) or "<li>-</li>"

    top_zero = div_sig.get("top_zero_api_misfires", [])
    top_zero = top_zero if isinstance(top_zero, list) else []
    top_zero_html = "".join(f"<li>{str(x)}</li>" for x in top_zero[:3]) or "<li>-</li>"

    recommendation = "Kernel law update can proceed in guarded mode."
    if match_rate < 0.65:
        recommendation = "Divergence is high. Prefer conservative auto-revision and validate for 1 day."
    elif match_rate > 0.85:
        recommendation = "Alignment is strong. Small positive law updates are likely safe."

    guard_decision = str(decision.get("decision", "unknown"))
    guard_reason = str(decision.get("reason", "-"))
    guard_stage = str(decision.get("stage", "-"))
    guard_cls = "neu"
    if guard_decision == "approve":
        guard_cls = "pos"
    elif guard_decision in {"reject", "hold"}:
        guard_cls = "neg"
    applied = bool(apply_result.get("applied", False))
    apply_cls = "pos" if applied else "neg"
    apply_reason = str(apply_result.get("reason", "-"))

    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Kernel Revision Dashboard</title>
<style>
body{{font-family:Segoe UI,Arial,sans-serif;margin:16px;background:#f7f9fc;color:#1f2430}}
.kpi{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:12px}}
.card{{background:#fff;border:1px solid #dbe3ef;border-radius:10px;padding:10px;min-width:180px}}
.v{{font-size:20px;font-weight:700}}
table{{border-collapse:collapse;width:100%;background:#fff}}
th,td{{border:1px solid #e1e7f0;padding:8px;font-size:12px}}
th{{background:#f1f5fb;text-align:left}}
.grid{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.pos{{color:#0a7d34;font-weight:700}}
.neg{{color:#a12a2a;font-weight:700}}
.neu{{color:#485468}}
</style>
</head><body>
<h2>Kernel Auto-Revision Dashboard</h2>
<div class="kpi">
  <div class="card"><div>date</div><div class="v">{date or "-"}</div></div>
  <div class="card"><div>total cases</div><div class="v">{total}</div></div>
  <div class="card"><div>match_rate</div><div class="v">{match_rate:.4f}</div></div>
  <div class="card"><div>zero_api_overrides</div><div class="v">{_safe_int(div_sig.get("zero_api_overrides"), 0)}</div></div>
  <div class="card"><div>kernel_hard_correct</div><div class="v">{_safe_int(div_sig.get("kernel_hard_correct"), 0)}</div></div>
</div>

<div class="grid">
  <div>
    <h3>Zero-API Adjustments</h3>
    <table>
      <thead><tr><th>law</th><th>delta</th></tr></thead>
      <tbody>{''.join(law_rows) or '<tr><td colspan="2">no candidates</td></tr>'}</tbody>
    </table>
  </div>
  <div>
    <h3>Role Adjustments</h3>
    <table>
      <thead><tr><th>law</th><th>delta</th></tr></thead>
      <tbody>{''.join(role_rows) or '<tr><td colspan="2">no role candidates</td></tr>'}</tbody>
    </table>
  </div>
</div>

<div class="grid" style="margin-top:12px">
  <div>
    <h3>Fused Adjustments</h3>
    <table>
      <thead><tr><th>law</th><th>delta</th></tr></thead>
      <tbody>{''.join(fused_rows) or '<tr><td colspan="2">no fused candidates</td></tr>'}</tbody>
    </table>
  </div>
  <div>
    <h3>Rule Adjustments</h3>
    <table>
      <thead><tr><th>rule_id</th><th>change</th><th>confidence</th></tr></thead>
      <tbody>{''.join(rule_rows) or '<tr><td colspan="3">no candidates</td></tr>'}</tbody>
    </table>
  </div>
</div>

<div class="card" style="margin-top:12px">
  <h3 style="margin-top:0">Fusion Metadata</h3>
  <p>alpha={_safe_float(fusion_meta.get("alpha"), 0.0):.3f}, clamp={_safe_float(fusion_meta.get("clamp"), 0.0):.3f}</p>
</div>

<div class="grid" style="margin-top:12px">
  <div class="card">
    <h3 style="margin-top:0">Top Kernel Misfires</h3>
    <ul>{top_kernel_html}</ul>
  </div>
  <div class="card">
    <h3 style="margin-top:0">Top Zero-API Misfires</h3>
    <ul>{top_zero_html}</ul>
  </div>
</div>

<div class="card" style="margin-top:12px">
  <h3 style="margin-top:0">Guard Decision</h3>
  <p><b class="{guard_cls}">{guard_decision}</b> ({guard_stage})</p>
  <p>{guard_reason}</p>
</div>

<div class="card" style="margin-top:12px">
  <h3 style="margin-top:0">Revision Apply Status</h3>
  <p>Applied: <b class="{apply_cls}">{str(applied).lower()}</b></p>
  <p>{apply_reason}</p>
</div>

<div class="card" style="margin-top:12px">
  <h3 style="margin-top:0">Recommendation</h3>
  <p>{recommendation}</p>
</div>
</body></html>"""

    out.write_text(html, encoding="utf-8")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Build kernel revision dashboard HTML.")
    parser.add_argument("--candidates-json", default=str(DEFAULT_CANDIDATES_PATH))
    parser.add_argument("--stats-json", default=str(DEFAULT_STATS_PATH))
    parser.add_argument("--decision-json", default=str(DEFAULT_DECISION_PATH))
    parser.add_argument("--apply-result-json", default=str(DEFAULT_APPLY_RESULT_PATH))
    parser.add_argument("--output-html", default=str(DEFAULT_OUTPUT_HTML))
    args = parser.parse_args()
    out = build_kernel_revision_dashboard(
        candidates_json=Path(args.candidates_json),
        stats_json=Path(args.stats_json),
        decision_json=Path(args.decision_json),
        apply_result_json=Path(args.apply_result_json),
        output_html=Path(args.output_html),
    )
    print(f"kernel_revision_dashboard={out}")


if __name__ == "__main__":
    main()
