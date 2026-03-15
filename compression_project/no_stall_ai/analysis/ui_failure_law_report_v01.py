from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def load_json(path: str | Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _scenario_confidence_map(report_payload: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    low_confidence = {
        str(item.get("scenario", "")): item
        for item in report_payload.get("low_confidence_cases", [])
    }
    top_confusions = {
        str(item.get("scenario", "")): item
        for item in report_payload.get("top_confusions", [])
    }
    mapping: Dict[str, Dict[str, Any]] = {}
    for scenario, item in low_confidence.items():
        mapping.setdefault(scenario, {}).update(item)
    for scenario, item in top_confusions.items():
        mapping.setdefault(scenario, {}).update(item)
    return mapping


def build_markdown(law_payload: Dict[str, Any], report_payload: Dict[str, Any]) -> str:
    laws = law_payload.get("laws", {})
    top_laws = law_payload.get("top_laws", [])
    scenario_to_laws = law_payload.get("scenario_to_laws", [])
    confidence_summary = report_payload.get("confidence_summary", {})
    confidence_by_scenario = _scenario_confidence_map(report_payload)
    law_stability_trend = report_payload.get("law_stability_trend", {}) or {}
    law_stability_trend_summary = report_payload.get("law_stability_trend_summary", {}) or {}
    law_stability_streak_summary = report_payload.get("law_stability_streak_summary", {}) or {}

    lines: List[str] = []
    lines.append("# UI Failure Laws v01")
    lines.append("")
    lines.append("## Overview")
    lines.append("")
    lines.append("- Meaning Layer: compare / semantic_wait / DOM-state signals")
    lines.append("- Structure Layer: classifier v04 / dominant-signal subtype classification")
    lines.append("- Law Layer: structural laws mapped from classified subtypes")
    lines.append("- Evaluation Layer: confidence, margin, confusion candidates")
    lines.append("")
    lines.append("## Confidence Summary")
    lines.append("")
    lines.append(f"- Average Confidence: `{confidence_summary.get('average_confidence', 0)}`")
    lines.append(f"- Min Confidence: `{confidence_summary.get('min_confidence', 0)}`")
    lines.append(f"- Max Confidence: `{confidence_summary.get('max_confidence', 0)}`")
    lines.append(f"- Average Signal Margin: `{confidence_summary.get('average_signal_margin', 0)}`")
    lines.append("")
    lines.append("## Top Laws")
    lines.append("")
    for item in top_laws:
        lines.append(f"### {item.get('law_id', '')}")
        lines.append(f"- Title: `{item.get('title', '')}`")
        lines.append(f"- Count: `{item.get('count', 0)}`")
        lines.append(f"- Summary: {item.get('summary', '')}")
        lines.append("")

    lines.append("## Law List")
    lines.append("")
    for law_id, law in laws.items():
        lines.append(f"### {law_id}")
        lines.append(f"- Title: `{law.get('title', '')}`")
        lines.append(f"- Summary: {law.get('summary', '')}")
        lines.append("")

    lines.append("## Law Stability Trend")
    lines.append("")
    lines.append("- 直近 2 回の `stability_score` を比較した観測結果です。")
    if law_stability_trend_summary:
        lines.append(
            "- Summary: "
            f"total=`{law_stability_trend_summary.get('total_laws', 0)}`, "
            f"improving=`{law_stability_trend_summary.get('improving_count', 0)}`, "
            f"stable=`{law_stability_trend_summary.get('stable_count', 0)}`, "
            f"declining=`{law_stability_trend_summary.get('declining_count', 0)}`"
        )
    lines.append("")
    if law_stability_trend:
        for law_id, trend_meta in law_stability_trend.items():
            trend = str(trend_meta.get("trend", "Stable"))
            prefix = "⚠ " if trend == "Declining" else ""
            previous_score = trend_meta.get("previous_score")
            current_score = trend_meta.get("current_score")
            streak = int((law_stability_streak_summary.get(law_id, {}) or {}).get("declining_streak", 0))
            streak_suffix = f" x{streak}" if trend == "Declining" and streak > 0 else ""
            lines.append(
                f"- {prefix}`{law_id}` -> `{trend}{streak_suffix}` "
                f"(previous={previous_score}, current={current_score})"
            )
    else:
        lines.append("- trend data is not available yet.")
    lines.append("")

    lines.append("## Scenario Mapping")
    lines.append("")
    lines.append("| Scenario | Family | Subtype | Laws | Confidence Notes |")
    lines.append("| --- | --- | --- | --- | --- |")
    for item in scenario_to_laws:
        scenario = str(item.get("scenario", ""))
        confidence_meta = confidence_by_scenario.get(scenario, {})
        notes: List[str] = []
        if "confidence" in confidence_meta:
            notes.append(f"confidence={confidence_meta.get('confidence')}")
        if "signal_margin" in confidence_meta:
            notes.append(f"margin={confidence_meta.get('signal_margin')}")
        if confidence_meta.get("confusion_candidates"):
            notes.append(
                "confusion="
                + ",".join(
                    str(candidate.get("failure_type", ""))
                    for candidate in confidence_meta.get("confusion_candidates", [])[:2]
                )
            )
        laws_text = ", ".join(item.get("laws", []))
        lines.append(
            f"| `{scenario}` | `{item.get('failure_family', '')}` | "
            f"`{item.get('failure_type', '')}` | `{laws_text}` | {'; '.join(notes)} |"
        )
    lines.append("")

    lines.append("## Recommendations")
    lines.append("")
    lines.append("- `LAW_DELAYED_CONTENT_READY`: content readiness check を先行する。")
    lines.append("- `LAW_DELAYED_SUBTREE_READY`: subtree/iframe appearance wait を優先する。")
    lines.append("- `LAW_AMBIGUITY_DUPLICATE_IDENTITY`: duplicate target の disambiguation を要求する。")
    lines.append("- `LAW_IDENTITY_DRIFT_RELABEL`: relabel 後の再評価と confirm flow を明示する。")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Render UI Failure Laws markdown report.")
    parser.add_argument("--law-map-json", required=True)
    parser.add_argument("--report-json", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    law_payload = load_json(args.law_map_json)
    report_payload = load_json(args.report_json)
    markdown = build_markdown(law_payload, report_payload)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "ui_failure_laws_v01.md"
    output_path.write_text(markdown, encoding="utf-8")
    print(f"law_report_md={output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
