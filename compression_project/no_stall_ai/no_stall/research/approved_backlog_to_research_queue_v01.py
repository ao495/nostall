from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Set

from no_stall.research.research_queue_v01 import enqueue_research_task_v01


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


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except Exception:
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except Exception:
        return default


def _kind_from_template(template: str) -> str:
    t = str(template).strip().lower()
    if "ceiling_break" in t:
        return "mutation_variance_test"
    if "diversity" in t:
        return "diversity_expansion"
    if "strict" in t or "validation" in t:
        return "law_validation"
    return "mutation_variance_test"


def _params_from_row(row: Dict[str, Any]) -> Dict[str, Any]:
    changes = row.get("recommended_param_changes", [])
    params: Dict[str, Any] = {}
    if isinstance(changes, list):
        for change in changes:
            if not isinstance(change, dict):
                continue
            name = str(change.get("param", "")).strip()
            if not name:
                continue
            delta = _safe_float(change.get("delta", 0.0), 0.0)
            direction = str(change.get("direction", "increase")).strip().lower()
            value = delta if direction == "increase" else -delta
            params[name] = value
    params["_from_approved_backlog"] = True
    params["_source_id"] = str(row.get("source_id", "")).strip()
    params["_source_type"] = str(row.get("source_type", "")).strip()
    params["_suggested_template"] = str(row.get("suggested_template", "")).strip()
    return params


def _dedupe_key(row: Dict[str, Any]) -> str:
    source_id = str(row.get("source_id", "")).strip()
    template = str(row.get("suggested_template", "")).strip()
    return f"{source_id}|{template}"


def _existing_dedupe_keys_from_queue(root_dir: str) -> Set[str]:
    qpath = Path(root_dir) / "research_queue.jsonl"
    rows = _read_jsonl(qpath)
    keys: Set[str] = set()
    for row in rows:
        params = row.get("params", {}) if isinstance(row.get("params"), dict) else {}
        source_id = str(params.get("_source_id", "")).strip()
        template = str(params.get("_suggested_template", "")).strip()
        if source_id and template:
            keys.add(f"{source_id}|{template}")
    return keys


def run_approved_backlog_to_research_queue_v01(
    *,
    review_jsonl: Path,
    out_approved_queue_jsonl: Path,
    out_summary_json: Path,
    queue_root_dir: str = "no_stall/research/queue",
    top_n: int = 50,
) -> Dict[str, Any]:
    rows = _read_jsonl(review_jsonl)
    approved = [r for r in rows if str(r.get("decision", "")).strip() == "approved"]
    approved.sort(key=lambda r: _safe_float(r.get("priority_score", 0.0), 0.0), reverse=True)
    approved = approved[: max(1, int(top_n))]

    existing_keys = _existing_dedupe_keys_from_queue(queue_root_dir)
    seen_in_run: Set[str] = set()
    out_rows: List[Dict[str, Any]] = []
    skipped_duplicates = 0

    for row in approved:
        dedupe = _dedupe_key(row)
        if not dedupe.strip():
            continue
        if dedupe in existing_keys or dedupe in seen_in_run:
            skipped_duplicates += 1
            out_rows.append(
                {
                    "record_type": "approved_to_queue",
                    "source_id": str(row.get("source_id", "")).strip(),
                    "suggested_template": str(row.get("suggested_template", "")).strip(),
                    "status": "skipped_duplicate",
                    "reason": "existing_source_template_pair",
                }
            )
            continue
        seen_in_run.add(dedupe)

        template = str(row.get("suggested_template", "")).strip()
        kind = _kind_from_template(template)
        params = _params_from_row(row)
        priority = _safe_float(row.get("priority_score", 0.0), 0.0)
        confidence = _safe_float(row.get("confidence", 0.5), 0.5)
        enqueue = enqueue_research_task_v01(
            kind=kind,
            priority=priority,
            params=params,
            research_phase="exploration",
            source="user",
            parent_task_id=str(row.get("source_id", "")).strip() or None,
            cycles=1,
            expected_gain=confidence,
            uncertainty=max(0.1, 1.0 - confidence),
            cost_estimate=0.2,
            risk=0.2,
            root_dir=queue_root_dir,
        )
        if enqueue.get("ok"):
            out_rows.append(
                {
                    "record_type": "approved_to_queue",
                    "source_id": str(row.get("source_id", "")).strip(),
                    "suggested_template": template,
                    "status": "enqueued",
                    "task_id": str(enqueue.get("task_id", "")),
                    "kind": kind,
                }
            )
        else:
            out_rows.append(
                {
                    "record_type": "approved_to_queue",
                    "source_id": str(row.get("source_id", "")).strip(),
                    "suggested_template": template,
                    "status": "rejected",
                    "reason": str(enqueue.get("reason", "enqueue_failed")),
                    "kind": kind,
                }
            )

    out_approved_queue_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with out_approved_queue_jsonl.open("w", encoding="utf-8") as fp:
        for row in out_rows:
            fp.write(json.dumps(row, ensure_ascii=False) + "\n")

    enqueued_count = sum(1 for r in out_rows if str(r.get("status", "")) == "enqueued")
    rejected_count = sum(1 for r in out_rows if str(r.get("status", "")) == "rejected")
    skipped_count = sum(1 for r in out_rows if str(r.get("status", "")) == "skipped_duplicate")
    summary = {
        "version": "approved_backlog_to_research_queue_v01",
        "source_review_jsonl": str(review_jsonl),
        "out_approved_queue_jsonl": str(out_approved_queue_jsonl),
        "queue_root_dir": str(queue_root_dir),
        "approved_count": len(approved),
        "processed_count": len(out_rows),
        "enqueued_count": enqueued_count,
        "rejected_count": rejected_count,
        "skipped_duplicate_count": skipped_count + int(skipped_duplicates),
        "top_n": max(1, int(top_n)),
    }
    out_summary_json.parent.mkdir(parents=True, exist_ok=True)
    out_summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    p = argparse.ArgumentParser(description="Send approved backlog items to research queue.")
    p.add_argument("--review-jsonl", default="no_stall/research/research_backlog_review_v01.jsonl")
    p.add_argument("--out-approved-queue-jsonl", default="no_stall/research/approved_research_queue_v01.jsonl")
    p.add_argument("--out-summary-json", default="no_stall/research/approved_backlog_to_queue_summary_v01.json")
    p.add_argument("--queue-root-dir", default="no_stall/research/queue")
    p.add_argument("--top-n", type=int, default=50)
    args = p.parse_args()

    payload = run_approved_backlog_to_research_queue_v01(
        review_jsonl=Path(args.review_jsonl),
        out_approved_queue_jsonl=Path(args.out_approved_queue_jsonl),
        out_summary_json=Path(args.out_summary_json),
        queue_root_dir=str(args.queue_root_dir),
        top_n=max(1, int(args.top_n)),
    )
    print(f"approved_research_queue_jsonl={args.out_approved_queue_jsonl}")
    print(f"enqueued_count={payload.get('enqueued_count', 0)}")


if __name__ == "__main__":
    main()
