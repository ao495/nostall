"""Build D3 evolution monitor from rule candidates and reasoner daily report."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _append_history_entry(
    history_path: Path,
    rule_payload: Dict[str, Any],
    reasoner_payload: Dict[str, Any],
) -> None:
    report = reasoner_payload.get("report", reasoner_payload) if isinstance(reasoner_payload, dict) else {}
    entry = {
        "generated_utc": rule_payload.get("generated_utc")
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "rule_source_success_rate": _safe_float(rule_payload.get("rule_source_success_rate"), 0.0),
        "total_failure_to_success": int(rule_payload.get("total_failure_to_success", 0) or 0),
        "rule_count": int(rule_payload.get("rule_count", 0) or 0),
        "reasoner": {
            "total_runs": int(report.get("total_runs", 0) or 0),
            "retry_triggered_runs": int(report.get("retry_triggered_runs", 0) or 0),
            "failure_to_success_rate": _safe_float(report.get("failure_to_success_rate"), 0.0),
            "policy_source_count": report.get("policy_source_count", {}),
        },
        "rules": [
            {
                "name": r.get("name"),
                "rule_hit": (r.get("condition") or {}).get("rule_hit"),
                "recommended_policy": r.get("recommended_policy"),
                "weight": _safe_float(r.get("weight"), 1.0),
                "weight_next": _safe_float(r.get("weight_next"), 1.0),
                "policy_score": _safe_float(r.get("policy_score"), 0.0),
                "support": _safe_float(r.get("support"), 0.0),
                "confidence": _safe_float(r.get("confidence"), 0.0),
                "impact_core_score": _safe_float(r.get("impact_core_score"), 0.0),
                "impact_drift_reduction": _safe_float(r.get("impact_drift_reduction"), 0.0),
                "sample_size": int(r.get("sample_size", 0) or 0),
            }
            for r in (rule_payload.get("rules") or [])
            if isinstance(r, dict)
        ],
    }

    history_path.parent.mkdir(parents=True, exist_ok=True)
    if history_path.exists():
        lines = [ln for ln in history_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if lines:
            try:
                last = json.loads(lines[-1])
                if last.get("generated_utc") == entry["generated_utc"]:
                    return
            except json.JSONDecodeError:
                pass
    with history_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _read_history(history_path: Path) -> List[Dict[str, Any]]:
    if not history_path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    for line in history_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def _build_merge_candidates(rule_payload: Dict[str, Any]) -> Dict[str, Any]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for rule in rule_payload.get("rules", []):
        if not isinstance(rule, dict):
            continue
        policy = str(rule.get("recommended_policy") or "unknown")
        groups.setdefault(policy, []).append(rule)

    candidates: List[Dict[str, Any]] = []
    for policy, rules in groups.items():
        rules.sort(key=lambda r: _safe_float(r.get("policy_score"), 0.0), reverse=True)
        top = rules[:3]
        if not top:
            continue
        candidates.append(
            {
                "name": f"merge_{policy}".replace("-", "_"),
                "recommended_policy": policy,
                "rule_hits": [str((r.get("condition") or {}).get("rule_hit", "unknown")) for r in top],
                "combined_policy_score": round(sum(_safe_float(r.get("policy_score"), 0.0) for r in top), 6),
                "avg_confidence": round(
                    sum(_safe_float(r.get("confidence"), 0.0) for r in top) / len(top), 4
                ),
                "avg_impact_core_score": round(
                    sum(_safe_float(r.get("impact_core_score"), 0.0) for r in top) / len(top), 4
                ),
                "rules": [str(r.get("name") or "") for r in top],
            }
        )
    candidates.sort(key=lambda c: _safe_float(c.get("combined_policy_score"), 0.0), reverse=True)
    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "candidate_count": len(candidates),
        "candidates": candidates,
    }


def _render_html(payload: Dict[str, Any]) -> str:
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Rule Evolution Monitor</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f6f8fb; color:#111827; }}
    .wrap {{ max-width:1200px; margin:18px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d9e0ea; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:10px; }}
    @media (min-width:900px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    .chart {{ width:100%; min-height:230px; border:1px solid #e5e7eb; border-radius:8px; background:#fcfdff; }}
    .muted {{ color:#6b7280; font-size:12px; }}
    code {{ background:#eef2f7; padding:1px 4px; border-radius:4px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Rule Evolution Monitor (D3)</h2>
      <div class="muted">generated_utc={payload.get("generated_utc")}, history_points={payload.get("history_points", 0)}</div>
    </div>
    <div class="grid">
      <div class="card"><div class="muted">Latest Rule Count</div><div style="font-size:20px;font-weight:700;">{payload.get("latest_rule_count", 0)}</div></div>
      <div class="card"><div class="muted">Latest Source Success</div><div style="font-size:20px;font-weight:700;">{payload.get("latest_rule_source_success_rate", 0.0)}</div></div>
      <div class="card"><div class="muted">Latest Failure→Success</div><div style="font-size:20px;font-weight:700;">{payload.get("latest_failure_to_success_rate", 0.0)}</div></div>
      <div class="card"><div class="muted">Merge Candidates</div><div style="font-size:20px;font-weight:700;">{payload.get("merge_candidate_count", 0)}</div></div>
    </div>
    <div class="grid">
      <div class="card"><h3>Top Rule Weight Next</h3><div id="weight_chart" class="chart"></div></div>
      <div class="card"><h3>Policy Source Ratio</h3><div id="source_chart" class="chart"></div></div>
    </div>
    <div class="card">
      <h3>Top Rules (Latest)</h3>
      <pre><code>{json.dumps(payload.get("top_rules", []), ensure_ascii=False, indent=2)}</code></pre>
    </div>
  </div>
  <script>
    const D = {json.dumps(payload, ensure_ascii=False)};
    function esc(s) {{
      return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    }}
    function renderBars(elId, rows, keyLabel, keyValue, maxValue) {{
      const el = document.getElementById(elId);
      if (!el) return;
      if (!rows || !rows.length) {{
        el.innerHTML = '<div class="muted">No data</div>';
        return;
      }}
      const W = 620, rowH = 24, left = 180, top = 16;
      const H = top + rows.length * rowH + 24;
      const svgRows = rows.map((r, i) => {{
        const y = top + i * rowH;
        const v = Number(r[keyValue]) || 0;
        const w = Math.max(0, Math.min(1, v / maxValue)) * 320;
        return `
          <text x="8" y="${{y+14}}" font-size="11" fill="#374151">${{esc(r[keyLabel])}}</text>
          <rect x="${{left}}" y="${{y+4}}" width="${{w}}" height="7" fill="#1f5b8f"></rect>
          <text x="${{left+w+4}}" y="${{y+11}}" font-size="10" fill="#111827">${{v.toFixed(4)}}</text>
        `;
      }}).join("");
      el.innerHTML = `<svg viewBox="0 0 ${{W}} ${{H}}" width="100%" height="${{H}}"><rect x="0" y="0" width="${{W}}" height="${{H}}" fill="#fcfdff"></rect>${{svgRows}}</svg>`;
    }}
    renderBars("weight_chart", D.top_rules || [], "name", "weight_next", 3.0);
    renderBars("source_chart", D.policy_source_ratio || [], "source", "ratio", 1.0);
  </script>
</body></html>"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build D3 rule evolution monitor.")
    parser.add_argument("--rule-candidate-json", default="no_stall/research/rule_candidate_v1.json")
    parser.add_argument("--reasoner-daily-report", default="no_stall/research/reasoner_daily_report.json")
    parser.add_argument("--history-jsonl", default="no_stall/research/rule_weight_history.jsonl")
    parser.add_argument("--output-json", default="no_stall/research/rule_evolution_monitor.json")
    parser.add_argument("--output-html", default="no_stall/research/rule_evolution_monitor.html")
    parser.add_argument("--output-data-json", default="no_stall/research/rule_evolution_monitor_data.json")
    parser.add_argument("--merge-candidates-json", default="no_stall/research/rule_merge_candidates_v1.json")
    args = parser.parse_args()

    rule_path = Path(args.rule_candidate_json)
    reasoner_path = Path(args.reasoner_daily_report)
    history_path = Path(args.history_jsonl)

    rule_payload = _read_json(rule_path)
    reasoner_payload = _read_json(reasoner_path)
    _append_history_entry(history_path, rule_payload, reasoner_payload)
    history = _read_history(history_path)

    latest = history[-1] if history else {}
    top_rules = sorted(
        latest.get("rules", []),
        key=lambda r: _safe_float((r or {}).get("policy_score"), 0.0),
        reverse=True,
    )[:10]
    source_count = (latest.get("reasoner", {}) or {}).get("policy_source_count", {})
    total_source = sum(int(v or 0) for v in (source_count.values() if isinstance(source_count, dict) else []))
    source_ratio = []
    if isinstance(source_count, dict) and total_source > 0:
        source_ratio = [
            {"source": str(k), "ratio": round(int(v) / total_source, 4)} for k, v in source_count.items()
        ]
        source_ratio.sort(key=lambda x: x["ratio"], reverse=True)

    merge_payload = _build_merge_candidates(rule_payload)
    monitor_payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "history_points": len(history),
        "latest_rule_count": int(latest.get("rule_count", 0) or 0),
        "latest_rule_source_success_rate": _safe_float(latest.get("rule_source_success_rate"), 0.0),
        "latest_failure_to_success_rate": _safe_float(
            ((latest.get("reasoner", {}) or {}).get("failure_to_success_rate")), 0.0
        ),
        "top_rules": top_rules,
        "policy_source_ratio": source_ratio,
        "merge_candidate_count": int(merge_payload.get("candidate_count", 0)),
        "history_tail": history[-7:],
    }

    out_json = Path(args.output_json)
    out_html = Path(args.output_html)
    out_data = Path(args.output_data_json)
    out_merge = Path(args.merge_candidates_json)
    for p in [out_json, out_html, out_data, out_merge]:
        p.parent.mkdir(parents=True, exist_ok=True)

    out_json.write_text(json.dumps(monitor_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_data.write_text(json.dumps(monitor_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_html.write_text(_render_html(monitor_payload), encoding="utf-8")
    out_merge.write_text(json.dumps(merge_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"rule_evolution_monitor_json={out_json}")
    print(f"rule_evolution_monitor_html={out_html}")
    print(f"rule_evolution_monitor_data_json={out_data}")
    print(f"rule_merge_candidates_json={out_merge}")


if __name__ == "__main__":
    main()

