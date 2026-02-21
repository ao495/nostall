"""Build daily research report from core NoStall outputs."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _safe_int(v: Any, d: int = 0) -> int:
    try:
        if v is None:
            return d
        return int(v)
    except (TypeError, ValueError):
        return d


def _collect_metrics(data: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    hyper_summary = data.get("hyper_summary", {})
    lifecycle = data.get("law_lifecycle_data", {})
    evolution_tree = data.get("evolution_tree_summary", {})
    predictor = data.get("evolution_predictor_summary", {})
    anomaly = data.get("anomaly_report", {})
    drift = data.get("drift_forecast", {})
    stabilizer = data.get("stabilizer_actions", {})
    lineage_next = data.get("lineage_factor_next", {})
    health = data.get("health_report", {})
    lineage_effect = data.get("lineage_effect_report", {})
    reasoner_daily = data.get("reasoner_daily_report", {})
    reasoner_payload = reasoner_daily.get("report", reasoner_daily) if isinstance(reasoner_daily, dict) else {}

    metrics = {
        "hyper_count": _safe_int(hyper_summary.get("generated_count"), _safe_int(hyper_summary.get("count"), 0)),
        "hyper_top_score": _safe_float(hyper_summary.get("top_score"), 0.0),
        "law_stable_count": _safe_int(lifecycle.get("stable_count"), 0),
        "law_deprecated_count": _safe_int(lifecycle.get("deprecated_count"), 0),
        "evolution_nodes": _safe_int(evolution_tree.get("node_count"), 0),
        "lineage_mean_score": _safe_float(predictor.get("lineage_score_mean"), 0.0),
        "anomaly_risk_level": str(anomaly.get("risk_level", "unknown")),
        "anomaly_score": _safe_float(anomaly.get("anomaly_score"), 0.0),
        "drift_risk_level": str(drift.get("risk_level", "unknown")),
        "drift_risk_score": _safe_float(drift.get("risk_score"), 0.0),
        "stabilizer_bucket": str((stabilizer.get("risk") or {}).get("bucket", "low")),
        "lineage_factor_after": _safe_float((stabilizer.get("after") or {}).get("lineage_factor"), 0.0),
        "lineage_factor_next": _safe_float(lineage_next.get("next"), 0.0),
        "health_status": str(health.get("status", "unknown")),
        "health_fail_count": _safe_int((health.get("overall") or {}).get("fail_count"), 0),
        "lineage_effect_mean_delta": _safe_float(lineage_effect.get("mean_delta"), 0.0),
        "lineage_effect_mean_shift": _safe_float(lineage_effect.get("mean_rank_shift"), 0.0),
        "reasoner_daily": {
            "policy_counts": reasoner_payload.get("policy_mode_requested_count", {}),
            "policy_source_counts": reasoner_payload.get("policy_source_count", {}),
            "success_rate": reasoner_payload.get("failure_to_success_rate", 0.0),
            "core_score_before_avg": reasoner_payload.get("average_core_score_before"),
            "core_score_after_avg": reasoner_payload.get("average_core_score_after"),
            "core_score_after_by_source": reasoner_payload.get("average_core_score_after_by_source", {}),
            "failure_to_success": reasoner_payload.get("failure_to_success_rate", 0.0),
            "drift_reduction_avg": reasoner_payload.get("drift_reduction_avg"),
            "rule_hits": reasoner_payload.get("reason_for_policy", {}),
            "total_runs": _safe_int(reasoner_payload.get("total_runs"), 0),
            "retry_triggered_runs": _safe_int(reasoner_payload.get("retry_triggered_runs"), 0),
        },
    }
    return metrics


def _build_comments(metrics: Dict[str, Any]) -> List[str]:
    out: List[str] = []

    if metrics["drift_risk_level"] == "red" or metrics["anomaly_risk_level"] == "red":
        out.append("リスクレベルは高め。stabilizerとlineage係数の変化を優先監視してください。")
    elif metrics["drift_risk_level"] == "yellow" or metrics["anomaly_risk_level"] == "yellow":
        out.append("軽度の異常傾向あり。翌日のlineage_effectとhyper件数を確認してください。")
    else:
        out.append("異常検知は安定域。現在の夜間運転を継続できます。")

    if metrics["hyper_count"] <= 0:
        out.append("Hyper候補が未生成です。concept供給またはmix閾値を見直してください。")
    else:
        out.append(f"Hyper候補は {metrics['hyper_count']} 件。探索ラインは稼働中です。")

    if metrics["law_deprecated_count"] > metrics["law_stable_count"]:
        out.append("退役法則が安定法則を上回っています。lifecycle閾値の再調整を推奨します。")
    else:
        out.append("法則ライフサイクルは概ね健全です。")

    if metrics["health_fail_count"] > 0:
        out.append(f"Healthで失敗ライン {metrics['health_fail_count']} 件を検出。対象ラインのログ確認を推奨。")

    reasoner_daily = metrics.get("reasoner_daily", {}) if isinstance(metrics.get("reasoner_daily"), dict) else {}
    reasoner_runs = _safe_int(reasoner_daily.get("total_runs"), 0)
    if reasoner_runs > 0:
        retry_runs = _safe_int(reasoner_daily.get("retry_triggered_runs"), 0)
        improve = _safe_float(reasoner_daily.get("failure_to_success"), 0.0)
        out.append(
            f"Reasoner日次: runs={reasoner_runs}, retry={retry_runs}, failure→success={improve:.2%}"
        )
    else:
        out.append("Reasoner日次: 実行ログが未収集です。Reasoner Daily Report パイプラインを確認してください。")

    return out


def _render_html(payload: Dict[str, Any]) -> str:
    metrics = payload["metrics"]
    comments = payload["comments"]
    generated = payload["generated_utc"]
    reasoner_daily = metrics.get("reasoner_daily", {}) if isinstance(metrics.get("reasoner_daily"), dict) else {}
    reasoner_policy = reasoner_daily.get("policy_counts", {}) if isinstance(reasoner_daily.get("policy_counts"), dict) else {}
    reasoner_rules = reasoner_daily.get("rule_hits", {}) if isinstance(reasoner_daily.get("rule_hits"), dict) else {}
    return f"""<!doctype html>
<html lang="ja"><head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>NoStall Daily Research Report</title>
  <style>
    body {{ margin:0; font-family:"Segoe UI","Yu Gothic UI",sans-serif; background:#f7f9fc; color:#1f2937; }}
    .wrap {{ max-width:1100px; margin:18px auto; padding:0 16px 20px; }}
    .card {{ background:#fff; border:1px solid #d8dee9; border-radius:10px; padding:12px; margin-bottom:12px; }}
    .grid {{ display:grid; grid-template-columns:1fr; gap:10px; }}
    @media (min-width:880px) {{ .grid {{ grid-template-columns:1fr 1fr; }} }}
    .k {{ color:#4b5563; font-size:13px; }}
    .v {{ font-size:20px; font-weight:700; margin-top:4px; }}
    ul {{ margin:8px 0 0 18px; }}
    code {{ background:#eef2f7; padding:1px 4px; border-radius:4px; }}
  </style>
</head><body>
  <div class="wrap">
    <div class="card">
      <h2>NoStall Daily Research Report</h2>
      <div>generated_utc: {generated}</div>
    </div>
    <div class="grid">
      <div class="card"><div class="k">Hyper Count</div><div class="v">{metrics["hyper_count"]}</div></div>
      <div class="card"><div class="k">Hyper Top Score</div><div class="v">{metrics["hyper_top_score"]:.4f}</div></div>
      <div class="card"><div class="k">Law Stable / Deprecated</div><div class="v">{metrics["law_stable_count"]} / {metrics["law_deprecated_count"]}</div></div>
      <div class="card"><div class="k">Evolution Nodes</div><div class="v">{metrics["evolution_nodes"]}</div></div>
      <div class="card"><div class="k">Anomaly / Drift Risk</div><div class="v">{metrics["anomaly_risk_level"]} / {metrics["drift_risk_level"]}</div></div>
      <div class="card"><div class="k">Health Status</div><div class="v">{metrics["health_status"]}</div></div>
      <div class="card"><div class="k">Stabilizer Bucket</div><div class="v">{metrics["stabilizer_bucket"]}</div></div>
      <div class="card"><div class="k">Lineage Factor (after / next)</div><div class="v">{metrics["lineage_factor_after"]:.4f} / {metrics["lineage_factor_next"]:.4f}</div></div>
      <div class="card"><div class="k">Reasoner Runs / Retry</div><div class="v">{reasoner_daily.get("total_runs", 0)} / {reasoner_daily.get("retry_triggered_runs", 0)}</div></div>
      <div class="card"><div class="k">Reasoner CoreScore (before / after)</div><div class="v">{reasoner_daily.get("core_score_before_avg")} / {reasoner_daily.get("core_score_after_avg")}</div></div>
      <div class="card"><div class="k">Reasoner Failure→Success</div><div class="v">{reasoner_daily.get("failure_to_success", 0.0):.4f}</div></div>
      <div class="card"><div class="k">Reasoner Drift Reduction Avg</div><div class="v">{reasoner_daily.get("drift_reduction_avg")}</div></div>
    </div>
    <div class="card">
      <h3>Daily Summary</h3>
      <ul>
        {"".join(f"<li>{c}</li>" for c in comments)}
      </ul>
    </div>
    <div class="card">
      <h3>Reasoner Daily Snapshot</h3>
      <pre><code>{json.dumps({"policy_counts": reasoner_policy, "rule_hits": reasoner_rules}, ensure_ascii=False, indent=2)}</code></pre>
    </div>
    <div class="card">
      <h3>Raw Metrics Snapshot</h3>
      <pre><code>{json.dumps(metrics, ensure_ascii=False, indent=2)}</code></pre>
    </div>
  </div>
</body></html>"""


def _paths_with_labels(args: argparse.Namespace) -> List[Tuple[str, Path]]:
    return [
        ("hyper_summary", Path(args.hyper_summary)),
        ("law_lifecycle_data", Path(args.law_lifecycle_data)),
        ("evolution_tree_summary", Path(args.evolution_tree_summary)),
        ("evolution_predictor_summary", Path(args.evolution_predictor_summary)),
        ("anomaly_report", Path(args.anomaly_report)),
        ("drift_forecast", Path(args.drift_forecast)),
        ("stabilizer_actions", Path(args.stabilizer_actions)),
        ("lineage_factor_next", Path(args.lineage_factor_next)),
        ("health_report", Path(args.health_report)),
        ("lineage_effect_report", Path(args.lineage_effect_report)),
        ("reasoner_daily_report", Path(args.reasoner_daily_report)),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Build NoStall daily research report.")
    parser.add_argument("--hyper-summary", default="no_stall/research/hyper_summary.json")
    parser.add_argument("--law-lifecycle-data", default="no_stall/research/law_lifecycle_data.json")
    parser.add_argument("--evolution-tree-summary", default="no_stall/research/evolution_tree_summary.json")
    parser.add_argument("--evolution-predictor-summary", default="no_stall/research/evolution_predictor_summary.json")
    parser.add_argument("--anomaly-report", default="no_stall/research/anomaly_report.json")
    parser.add_argument("--drift-forecast", default="no_stall/research/drift_forecast.json")
    parser.add_argument("--stabilizer-actions", default="no_stall/research/stabilizer_actions.json")
    parser.add_argument("--lineage-factor-next", default="no_stall/research/lineage_factor_next.json")
    parser.add_argument("--health-report", default="no_stall/research/health_report.json")
    parser.add_argument("--lineage-effect-report", default="no_stall/research/lineage_effect_report.json")
    parser.add_argument("--reasoner-daily-report", default="no_stall/research/reasoner_daily_report.json")
    parser.add_argument("--output-json", default="no_stall/research/daily_research_report.json")
    parser.add_argument("--output-html", default="no_stall/research/daily_research_report.html")
    parser.add_argument("--output-data-json", default="no_stall/research/daily_research_report_data.json")
    args = parser.parse_args()

    raw: Dict[str, Dict[str, Any]] = {}
    sources: Dict[str, Dict[str, Any]] = {}
    for label, path in _paths_with_labels(args):
        raw[label] = _read_json(path)
        sources[label] = {"path": str(path), "exists": path.exists()}

    metrics = _collect_metrics(raw)
    comments = _build_comments(metrics)
    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "comments": comments,
        "sources": sources,
    }

    out_json = Path(args.output_json)
    out_html = Path(args.output_html)
    out_data_json = Path(args.output_data_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_data_json.parent.mkdir(parents=True, exist_ok=True)

    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_data_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    out_html.write_text(_render_html(payload), encoding="utf-8")

    print(f"daily_report_json={out_json}")
    print(f"daily_report_html={out_html}")
    print(f"daily_report_data_json={out_data_json}")


if __name__ == "__main__":
    main()
