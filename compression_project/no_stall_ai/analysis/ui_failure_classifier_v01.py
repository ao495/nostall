from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List

try:
    from .ui_failure_feature_extractor_v01 import (
        load_feature_vectors_from_compare,
        load_feature_vectors_from_traces,
    )
except ImportError:  # pragma: no cover - script execution fallback
    from analysis.ui_failure_feature_extractor_v01 import (
        load_feature_vectors_from_compare,
        load_feature_vectors_from_traces,
    )


def _contains_token(values: Iterable[str], token: str) -> bool:
    token = token.strip().lower()
    return any(token in str(value).strip().lower() for value in values)


def _score_confidence(axis_hits: int, matched_rules: int, fallback: bool) -> float:
    confidence = 0.2
    confidence += min(axis_hits, 1) * 0.5
    confidence += min(matched_rules, 2) * 0.15
    if fallback:
        confidence -= 0.2
    return max(0.05, min(1.0, round(confidence, 3)))


def classify_feature_vector(feature: Dict[str, Any]) -> Dict[str, Any]:
    ambiguity = bool(feature.get("ambiguity", False))
    identity_drift = bool(feature.get("identity_drift", False))
    delayed_subtree = bool(feature.get("delayed_subtree", False))
    semantic_wait = bool(feature.get("semantic_wait_flag", False))
    phase = str(feature.get("failure_phase", "unknown"))
    step_count = int(feature.get("step_count", 0))
    active_tab_final = str(feature.get("active_tab_final", ""))
    last_success_mode = str(feature.get("last_success_mode", ""))
    final_visible_nodes = list(feature.get("final_visible_nodes", []))
    initial_missing = list(feature.get("initial_missing_nodes", []))
    final_missing = list(feature.get("final_missing_nodes", []))
    visible_nodes = list(feature.get("final_visible_nodes", []))
    post_save_replan = int(feature.get("post_save_replan", 0))
    generalized_subtree_wait = int(feature.get("generalized_subtree_wait", 0))
    language_select_visible_changed = int(feature.get("language_select_visible_changed", 0))
    save_settings_enabled_changed = int(feature.get("save_settings_enabled_changed", 0))

    matched_rules = 0
    fallback = False

    if ambiguity:
        family = "ambiguity"
        if language_select_visible_changed:
            subtype = "duplicate_tab"
            matched_rules += 2
        elif active_tab_final == "general" and "real_save" in visible_nodes:
            subtype = "transient_duplicate_subtree"
            matched_rules += 2
        elif "real_save" in visible_nodes or "modal_confirm" in visible_nodes:
            subtype = "duplicate_save_buttons"
            matched_rules += 1
        else:
            subtype = "generic_ambiguity"
            fallback = True
    elif identity_drift:
        family = "identity_drift"
        if delayed_subtree or generalized_subtree_wait:
            subtype = "iframe_like_relabel"
            matched_rules += 2
        elif "inline_confirm" in last_success_mode and post_save_replan:
            subtype = "dynamic_relabel_after_save"
            matched_rules += 2
        else:
            subtype = "drift_other"
            fallback = True
    elif delayed_subtree:
        family = "delayed_subtree"
        if generalized_subtree_wait or active_tab_final == "general":
            subtype = "iframe_like_delayed_subtree"
            matched_rules += 2
        else:
            subtype = "delayed_subtree_generic"
            fallback = True
    else:
        family = "stability_band"
        if "real_save" in visible_nodes and any(str(node).startswith("fake_save_") for node in visible_nodes):
            if active_tab_final == "general" or step_count >= 4:
                subtype = "transient_duplicate_subtree"
            else:
                subtype = "duplicate_save_buttons"
            family = "ambiguity"
            matched_rules += 2
        elif semantic_wait and save_settings_enabled_changed:
            subtype = "delayed_enable_or_language_delay"
            matched_rules += 2
        elif language_select_visible_changed or "shadow" in feature.get("scenario", "") or "flicker" in feature.get("scenario", ""):
            subtype = "flicker_or_shadow_like"
            matched_rules += 1
        else:
            subtype = "unknown_generic"
            fallback = True

    axis_hits = sum(int(x) for x in (ambiguity, identity_drift, delayed_subtree))
    confidence = _score_confidence(axis_hits, matched_rules, fallback)

    return {
        "scenario": feature.get("scenario", ""),
        "failure_family": family,
        "failure_type": subtype,
        "axis": {
            "ambiguity": ambiguity,
            "identity_drift": identity_drift,
            "delayed_subtree": delayed_subtree,
        },
        "failure_phase": phase,
        "confidence": confidence,
        "features": {
            "semantic_wait_flag": semantic_wait,
            "step_count": step_count,
            "active_tab_final": active_tab_final,
            "last_success_mode": last_success_mode,
            "post_save_replan": post_save_replan,
            "generalized_subtree_wait": generalized_subtree_wait,
            "language_select_visible_changed": language_select_visible_changed,
            "save_settings_enabled_changed": save_settings_enabled_changed,
            "missing_initial_count": len(initial_missing),
            "missing_final_count": len(final_missing),
        },
    }


def classify_feature_vectors(vectors: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [classify_feature_vector(vector) for vector in vectors]


def _load_vectors_from_args(args: argparse.Namespace) -> List[Dict[str, Any]]:
    if args.table:
        return load_feature_vectors_from_compare(args.table)
    return load_feature_vectors_from_traces(args.inputs or [])


def main() -> int:
    parser = argparse.ArgumentParser(description="Classify UI failure traces using Failure Map v15 features.")
    parser.add_argument("--table", help="Path to ui_failure_compare_table_v01.csv")
    parser.add_argument("--inputs", nargs="+", help="Trace JSON files/directories/globs")
    parser.add_argument("--output-dir", required=True, help="Directory to write classifier artifacts")
    args = parser.parse_args()

    if not args.table and not args.inputs:
        parser.error("either --table or --inputs is required")

    vectors = _load_vectors_from_args(args)
    results = classify_feature_vectors(vectors)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    summary = {
        "version": "ui_failure_classifier_v01",
        "input_count": len(results),
        "family_counts": {},
        "type_counts": {},
        "results": results,
    }
    family_counts: Dict[str, int] = {}
    type_counts: Dict[str, int] = {}
    for result in results:
        family = str(result["failure_family"])
        failure_type = str(result["failure_type"])
        family_counts[family] = family_counts.get(family, 0) + 1
        type_counts[failure_type] = type_counts.get(failure_type, 0) + 1
    summary["family_counts"] = family_counts
    summary["type_counts"] = type_counts

    (output_dir / "ui_failure_classifier_v01.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"input_count={len(results)}")
    print(f"classifier_json={output_dir / 'ui_failure_classifier_v01.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
