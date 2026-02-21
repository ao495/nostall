"""Parallel Concept-Digger controller."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from no_stall.concept_digger.causal_view_mini import generate_causal_draft
from no_stall.concept_digger.common import append_jsonl, read_jsonl
from no_stall.concept_digger.evaluation_engine import evaluate_concept
from no_stall.concept_digger.fusion_engine import fuse_drafts
from no_stall.concept_digger.phenomenon_view_mini import generate_phenomenon_draft
from no_stall.concept_digger.structure_view_mini import generate_structure_draft
from no_stall.concept_digger.xp_feedback import append_xp


def _load_source_events(paths: List[Path], per_source_limit: int) -> List[Dict[str, Any]]:
    merged: List[Dict[str, Any]] = []
    for p in paths:
        rows = read_jsonl(p)
        if per_source_limit > 0:
            rows = rows[-per_source_limit:]
        merged.extend(rows)
    return merged


def run_cycle(
    source_paths: List[Path],
    concept_draft_jsonl: Path,
    concept_pool_jsonl: Path,
    xp_jsonl: Path,
    per_source_limit: int,
) -> Dict[str, Any]:
    events = _load_source_events(source_paths, per_source_limit=per_source_limit)
    structure = generate_structure_draft(events)
    causal = generate_causal_draft(events)
    phenomenon = generate_phenomenon_draft(events)
    drafts = [structure, causal, phenomenon]
    for d in drafts:
        append_jsonl(concept_draft_jsonl, d)

    concept = fuse_drafts(drafts)
    evaluation = evaluate_concept(concept, drafts)
    concept_row = {**concept, "evaluation": evaluation}
    append_jsonl(concept_pool_jsonl, concept_row)
    append_xp(xp_jsonl, concept, evaluation)
    return {
        "draft_file": str(concept_draft_jsonl),
        "pool_file": str(concept_pool_jsonl),
        "xp_file": str(xp_jsonl),
        "source_events": len(events),
        "quality_score": evaluation.get("quality_score", 0.0),
        "status": evaluation.get("status", "observe"),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Concept-Digger parallel cycle (3 views).")
    parser.add_argument("--api-jsonl", default="no_stall/ab_test/ab_output.jsonl")
    parser.add_argument("--math-jsonl", default="no_stall/mini_math/mini_math_results.jsonl")
    parser.add_argument("--behavior-jsonl", default="no_stall/mini_behavior/mini_behavior_log.jsonl")
    parser.add_argument("--concept-draft-jsonl", default="no_stall/concept_digger/concept_draft.jsonl")
    parser.add_argument("--concept-pool-jsonl", default="no_stall/concept_digger/concept_pool.jsonl")
    parser.add_argument("--xp-jsonl", default="no_stall/concept_digger/xp_feedback.jsonl")
    parser.add_argument("--per-source-limit", type=int, default=80)
    args = parser.parse_args()

    summary = run_cycle(
        source_paths=[Path(args.api_jsonl), Path(args.math_jsonl), Path(args.behavior_jsonl)],
        concept_draft_jsonl=Path(args.concept_draft_jsonl),
        concept_pool_jsonl=Path(args.concept_pool_jsonl),
        xp_jsonl=Path(args.xp_jsonl),
        per_source_limit=max(1, int(args.per_source_limit)),
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
