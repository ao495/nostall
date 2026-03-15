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
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return obj if isinstance(obj, dict) else {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
    except Exception:
        return []
    return rows


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except Exception:
        return default


def _rate(num: int, den: int) -> float:
    if den <= 0:
        return 0.0
    return round(float(num) / float(den), 6)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _count_status(rows: List[Dict[str, Any]], key: str, value: str) -> int:
    v = str(value).strip()
    return sum(1 for r in rows if str(r.get(key, "")).strip() == v)


def build_research_loop_summary_v01(
    *,
    hypothesis_queue_jsonl: Path,
    experiment_registry_jsonl: Path,
    law_candidate_registry_json: Path,
    validated_law_registry_json: Path,
    strategy_candidate_json: Path,
    research_plan_proposal_jsonl: Path,
    merged_backlog_jsonl: Path,
    backlog_review_jsonl: Path,
    approved_to_queue_jsonl: Path,
    out_json: Path,
    out_md: Path,
) -> Dict[str, Any]:
    hypothesis_rows = _read_jsonl(hypothesis_queue_jsonl)
    experiment_rows = _read_jsonl(experiment_registry_jsonl)
    law_candidate_payload = _read_json(law_candidate_registry_json)
    validated_law_payload = _read_json(validated_law_registry_json)
    strategy_payload = _read_json(strategy_candidate_json)
    plan_rows = _read_jsonl(research_plan_proposal_jsonl)
    merged_rows = _read_jsonl(merged_backlog_jsonl)
    review_rows = _read_jsonl(backlog_review_jsonl)
    approved_queue_rows = _read_jsonl(approved_to_queue_jsonl)

    counts = {
        "signal_count": len({str(r.get("signal_id", "")).strip() for r in hypothesis_rows if str(r.get("signal_id", "")).strip()}),
        "hypothesis_count": len(hypothesis_rows),
        "experiment_count": len(experiment_rows),
        "needs_replication_count": _count_status(experiment_rows, "status", "needs_replication"),
        "needs_counterexample_count": _count_status(experiment_rows, "status", "needs_counterexample"),
        "adoption_decision_count": sum(1 for r in experiment_rows if str(r.get("record_type", "")).strip() == "adoption_decision"),
        "law_candidate_count": _safe_int(law_candidate_payload.get("candidate_count", 0), 0),
        "validated_law_count": _safe_int(validated_law_payload.get("validated_law_count", 0), 0),
        "strategy_candidate_count": len(strategy_payload.get("strategy_candidates", []))
        if isinstance(strategy_payload.get("strategy_candidates"), list)
        else 0,
        "research_plan_proposal_count": len([r for r in plan_rows if str(r.get("record_type", "")).strip() == "research_plan_proposal"]),
        "merged_backlog_count": len(merged_rows),
        "approved_count": _count_status(review_rows, "decision", "approved"),
        "deferred_count": _count_status(review_rows, "decision", "deferred"),
        "rejected_count": _count_status(review_rows, "decision", "rejected"),
        "queue_enqueued_count": _count_status(approved_queue_rows, "status", "enqueued"),
        "queue_duplicate_skip_count": _count_status(approved_queue_rows, "status", "skipped_duplicate"),
    }

    funnel = {
        "hypothesis_to_experiment_rate": _rate(counts["experiment_count"], counts["hypothesis_count"]),
        "experiment_to_needs_counterexample_rate": _rate(counts["needs_counterexample_count"], counts["experiment_count"]),
        "candidate_to_validated_law_rate": _rate(counts["validated_law_count"], counts["law_candidate_count"]),
        "strategy_proposal_to_approved_rate": _rate(counts["approved_count"], counts["strategy_candidate_count"]),
        "approved_to_queue_enqueued_rate": _rate(counts["queue_enqueued_count"], counts["approved_count"]),
    }

    payload = {
        "version": "research_loop_summary_v01",
        "generated_utc": _now_iso(),
        "sources": {
            "hypothesis_queue_jsonl": str(hypothesis_queue_jsonl),
            "experiment_registry_jsonl": str(experiment_registry_jsonl),
            "law_candidate_registry_json": str(law_candidate_registry_json),
            "validated_law_registry_json": str(validated_law_registry_json),
            "strategy_candidate_json": str(strategy_candidate_json),
            "research_plan_proposal_jsonl": str(research_plan_proposal_jsonl),
            "merged_backlog_jsonl": str(merged_backlog_jsonl),
            "backlog_review_jsonl": str(backlog_review_jsonl),
            "approved_to_queue_jsonl": str(approved_to_queue_jsonl),
        },
        "counts": counts,
        "funnel_rates": funnel,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    lines = [
        "# Research Loop Summary v01",
        "",
        "## Counts",
        "",
    ]
    for k, v in counts.items():
        lines.append(f"- {k}: {v}")
    lines.extend(["", "## Funnel Rates", ""])
    for k, v in funnel.items():
        lines.append(f"- {k}: {v}")
    lines.append("")
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return payload


def main() -> None:
    p = argparse.ArgumentParser(description="Build global summary/funnel for research loop.")
    p.add_argument("--hypothesis-queue-jsonl", default="no_stall/research/hypothesis_queue_v01.jsonl")
    p.add_argument("--experiment-registry-jsonl", default="no_stall/research/experiment_registry_v01.jsonl")
    p.add_argument("--law-candidate-registry-json", default="no_stall/research/law_candidate_registry_v01.json")
    p.add_argument("--validated-law-registry-json", default="no_stall/research/validated_law_registry_v01.json")
    p.add_argument("--strategy-candidate-json", default="no_stall/research/strategy_candidate_v01.json")
    p.add_argument("--research-plan-proposal-jsonl", default="no_stall/research/research_plan_proposal_v01.jsonl")
    p.add_argument("--merged-backlog-jsonl", default="no_stall/research/merged_research_backlog_v01.jsonl")
    p.add_argument("--backlog-review-jsonl", default="no_stall/research/research_backlog_review_v01.jsonl")
    p.add_argument("--approved-to-queue-jsonl", default="no_stall/research/approved_research_queue_v01.jsonl")
    p.add_argument("--out-json", default="no_stall/research/research_loop_summary_v01.json")
    p.add_argument("--out-md", default="no_stall/research/research_loop_summary_v01.md")
    args = p.parse_args()

    payload = build_research_loop_summary_v01(
        hypothesis_queue_jsonl=Path(args.hypothesis_queue_jsonl),
        experiment_registry_jsonl=Path(args.experiment_registry_jsonl),
        law_candidate_registry_json=Path(args.law_candidate_registry_json),
        validated_law_registry_json=Path(args.validated_law_registry_json),
        strategy_candidate_json=Path(args.strategy_candidate_json),
        research_plan_proposal_jsonl=Path(args.research_plan_proposal_jsonl),
        merged_backlog_jsonl=Path(args.merged_backlog_jsonl),
        backlog_review_jsonl=Path(args.backlog_review_jsonl),
        approved_to_queue_jsonl=Path(args.approved_to_queue_jsonl),
        out_json=Path(args.out_json),
        out_md=Path(args.out_md),
    )
    print(f"research_loop_summary_json={args.out_json}")
    print(f"hypothesis_count={payload.get('counts', {}).get('hypothesis_count', 0)}")


if __name__ == "__main__":
    main()
