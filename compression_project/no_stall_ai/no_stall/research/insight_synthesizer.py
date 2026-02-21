"""Synthesize daily insights from NoStall research outputs."""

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


def build_insights(
    daily: Dict[str, Any],
    stabilizer: Dict[str, Any],
    drift: Dict[str, Any],
    anomaly: Dict[str, Any],
    hyper: Dict[str, Any],
) -> Dict[str, Any]:
    metrics = daily.get("metrics", {})
    comments = daily.get("comments", [])

    trend_up: List[Dict[str, Any]] = []
    trend_down: List[Dict[str, Any]] = []
    risk_flags: List[Dict[str, Any]] = []
    emerging_patterns: List[Dict[str, Any]] = []
    action_recommendation: List[str] = []

    hyper_count = _safe_int(metrics.get("hyper_count"), 0)
    if hyper_count > 0:
        trend_up.append(
            {
                "type": "hyper_active",
                "detail": f"Hyper候補が {hyper_count} 件生成されました。",
                "score": _safe_float(metrics.get("hyper_top_score"), 0.0),
            }
        )
    else:
        trend_down.append(
            {
                "type": "hyper_zero",
                "detail": "Hyper候補が0件です。concept供給またはmix閾値の確認が必要です。",
            }
        )

    stable_count = _safe_int(metrics.get("law_stable_count"), 0)
    deprecated_count = _safe_int(metrics.get("law_deprecated_count"), 0)
    if stable_count >= deprecated_count:
        trend_up.append(
            {
                "type": "law_stability",
                "detail": f"法則安定数が退役数以上です ({stable_count} / {deprecated_count})。",
            }
        )
    else:
        trend_down.append(
            {
                "type": "law_deprecation_pressure",
                "detail": f"退役数が安定数を上回っています ({deprecated_count} > {stable_count})。",
            }
        )

    anomaly_risk = str(metrics.get("anomaly_risk_level", "unknown")).lower()
    drift_risk = str(metrics.get("drift_risk_level", "unknown")).lower()
    if anomaly_risk in {"yellow", "red"}:
        risk_flags.append(
            {
                "risk": "anomaly_risk",
                "detail": f"Anomaly risk={anomaly_risk}, score={_safe_float(metrics.get('anomaly_score'), 0.0):.3f}",
            }
        )
    if drift_risk in {"yellow", "red"}:
        risk_flags.append(
            {
                "risk": "drift_risk",
                "detail": f"Drift risk={drift_risk}, score={_safe_float(metrics.get('drift_risk_score'), 0.0):.3f}",
            }
        )

    health_fail = _safe_int(metrics.get("health_fail_count"), 0)
    if health_fail > 0:
        risk_flags.append(
            {
                "risk": "health_failures",
                "detail": f"Health fail_count={health_fail}",
            }
        )

    stabilizer_bucket = str((stabilizer.get("risk") or {}).get("bucket", metrics.get("stabilizer_bucket", "low")))
    if stabilizer_bucket in {"mid", "high"}:
        risk_flags.append(
            {
                "risk": "stabilizer_intervention",
                "detail": f"stabilizer bucket={stabilizer_bucket}",
            }
        )

    top = hyper.get("top") or []
    for item in top[:3]:
        emerging_patterns.append(
            {
                "pattern": "emerging_hyper",
                "concept": item.get("concept_signature", ""),
                "score": _safe_float(item.get("hyper_score"), 0.0),
            }
        )

    if not emerging_patterns and hyper_count > 0:
        emerging_patterns.append(
            {
                "pattern": "hyper_present",
                "concept": "summary_only",
                "score": _safe_float(metrics.get("hyper_top_score"), 0.0),
            }
        )

    if risk_flags:
        action_recommendation.append("risk_flags に該当したラインの閾値と入力データを確認してください。")
    if any(t.get("type") == "hyper_zero" for t in trend_down):
        action_recommendation.append("concept供給を増やすか、mix/hyper閾値を一時的に緩和してください。")
    if _safe_float(metrics.get("lineage_factor_after"), 0.0) <= 0.01:
        action_recommendation.append("lineage_factor が低いため、tuning結果を確認してください。")
    if not action_recommendation:
        action_recommendation.append("現行パラメータで安定運転を継続してください。")

    # daily comments から最初の2件を補助知見として添える
    for c in comments[:2]:
        trend_up.append({"type": "daily_comment", "detail": str(c)})

    return {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "trend_up": trend_up,
        "trend_down": trend_down,
        "risk_flags": risk_flags,
        "emerging_patterns": emerging_patterns,
        "action_recommendation": action_recommendation,
        "snapshot": {
            "daily_metrics": metrics,
            "drift_forecast": drift.get("forecast", {}),
            "anomaly_score": anomaly.get("anomaly_score"),
            "stabilizer_delta": stabilizer.get("delta", {}),
        },
    }


def render_summary(insights: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("Insight Summary")
    lines.append(f"- generated_utc: {insights.get('generated_utc', '')}")

    for key in ("trend_up", "trend_down", "risk_flags", "emerging_patterns"):
        arr = insights.get(key, []) or []
        lines.append(f"- {key}: {len(arr)}")
        for item in arr[:5]:
            detail = item.get("detail") if isinstance(item, dict) else str(item)
            if not detail and isinstance(item, dict):
                detail = json.dumps(item, ensure_ascii=False)
            lines.append(f"  - {detail}")

    lines.append("- action_recommendation:")
    for r in insights.get("action_recommendation", []):
        lines.append(f"  - {r}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize daily insights.")
    parser.add_argument("--daily", default="no_stall/research/daily_research_report.json")
    parser.add_argument("--stabilizer", default="no_stall/research/stabilizer_actions.json")
    parser.add_argument("--drift", default="no_stall/research/drift_forecast.json")
    parser.add_argument("--anomaly", default="no_stall/research/anomaly_report.json")
    parser.add_argument("--hyper", default="no_stall/research/hyper_summary.json")
    parser.add_argument("--out-json", default="no_stall/research/insights.json")
    parser.add_argument("--out-jsonl", default="no_stall/research/insights.jsonl")
    parser.add_argument("--out-summary", default="no_stall/research/insight_summary.txt")
    args = parser.parse_args()

    daily = _read_json(Path(args.daily))
    stabilizer = _read_json(Path(args.stabilizer))
    drift = _read_json(Path(args.drift))
    anomaly = _read_json(Path(args.anomaly))
    hyper = _read_json(Path(args.hyper))

    insights = build_insights(daily, stabilizer, drift, anomaly, hyper)
    summary = render_summary(insights)

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(insights, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_jsonl = Path(args.out_jsonl)
    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_jsonl.open("a", encoding="utf-8") as f:
        f.write(json.dumps(insights, ensure_ascii=False) + "\n")

    out_summary = Path(args.out_summary)
    out_summary.parent.mkdir(parents=True, exist_ok=True)
    out_summary.write_text(summary, encoding="utf-8")

    print(f"insights_json={out_json}")
    print(f"insights_jsonl={out_jsonl}")
    print(f"insight_summary={out_summary}")


if __name__ == "__main__":
    main()
