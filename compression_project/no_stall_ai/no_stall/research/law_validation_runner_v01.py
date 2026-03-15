from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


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


def _kind_from_replication_key(replication_key: str) -> str:
    key = str(replication_key).strip()
    if ":" not in key:
        return "unknown"
    suffix = key.split(":", 1)[1].strip()
    return suffix or "unknown"


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False) + "\n")


def _validate_one(
    *,
    candidate: Dict[str, Any],
    context_type: str,
    min_validation_score: float,
    max_allowed_retraction_ratio: float,
) -> Dict[str, Any]:
    avg_evidence = _safe_float(candidate.get("avg_evidence_score", 0.0), 0.0)
    global_conf = _safe_float(candidate.get("global_confirmation_rate", 0.0), 0.0)
    retraction_ratio = _safe_float(candidate.get("global_retraction_ratio", 1.0), 1.0)

    if context_type == "adjacent_param":
        context_penalty = 0.05
    elif context_type == "cross_benchmark":
        context_penalty = 0.15
    else:
        context_penalty = 0.1

    score = max(0.0, min(1.0, (avg_evidence * 0.55) + (global_conf * 0.45) - context_penalty))
    pass_gate = score >= float(min_validation_score) and retraction_ratio <= float(max_allowed_retraction_ratio)
    if pass_gate:
        status = "passed"
        reason = "validation_score_and_retraction_gate_passed"
    elif score < float(min_validation_score):
        status = "failed"
        reason = "validation_score_below_threshold"
    else:
        status = "failed"
        reason = "retraction_ratio_above_threshold"

    return {
        "status": status,
        "reason": reason,
        "validation_score": round(score, 6),
        "avg_evidence_score": round(avg_evidence, 6),
        "global_confirmation_rate": round(global_conf, 6),
        "global_retraction_ratio": round(retraction_ratio, 6),
        "context_penalty": round(context_penalty, 6),
    }


def run_law_validation_runner_v01(
    *,
    candidate_registry_jsonl: Path,
    out_results_jsonl: Path,
    top_n: int = 3,
    min_validation_score: float = 0.55,
    max_allowed_retraction_ratio: float = 0.05,
) -> Dict[str, Any]:
    candidates = _read_jsonl(candidate_registry_jsonl)
    candidates = [r for r in candidates if isinstance(r, dict)]
    candidates.sort(
        key=lambda r: (
            _safe_float(r.get("avg_evidence_score", 0.0), 0.0),
            _safe_float(r.get("global_confirmation_rate", 0.0), 0.0),
        ),
        reverse=True,
    )
    selected = candidates[: max(1, int(top_n))]

    contexts = ("adjacent_param", "cross_benchmark")
    rows: List[Dict[str, Any]] = []
    for cand in selected:
        replication_key = str(cand.get("replication_key", "")).strip()
        kind = _kind_from_replication_key(replication_key)
        for context in contexts:
            result = _validate_one(
                candidate=cand,
                context_type=context,
                min_validation_score=float(min_validation_score),
                max_allowed_retraction_ratio=float(max_allowed_retraction_ratio),
            )
            row = {
                "version": "v0.1",
                "record_type": "law_validation_result",
                "timestamp": _now_iso(),
                "law_candidate_id": str(cand.get("law_candidate_id", "")),
                "replication_key": replication_key,
                "hypothesis_id": str(cand.get("hypothesis_id", "")),
                "kind": kind,
                "validation_context_type": context,
                **result,
            }
            _append_jsonl(out_results_jsonl, row)
            rows.append(row)

    passed = [r for r in rows if str(r.get("status", "")) == "passed"]
    failed = [r for r in rows if str(r.get("status", "")) == "failed"]
    payload = {
        "version": "law_validation_runner_v01",
        "generated_utc": _now_iso(),
        "source_candidate_registry_jsonl": str(candidate_registry_jsonl),
        "out_results_jsonl": str(out_results_jsonl),
        "candidate_count": len(candidates),
        "selected_candidate_count": len(selected),
        "validation_result_count": len(rows),
        "passed_count": len(passed),
        "failed_count": len(failed),
    }
    return payload


def main() -> None:
    p = argparse.ArgumentParser(description="Run lightweight validation for law candidates.")
    p.add_argument("--candidate-registry-jsonl", default="no_stall/research/law_candidate_registry_v01.jsonl")
    p.add_argument("--out-results-jsonl", default="no_stall/research/law_validation_results_v01.jsonl")
    p.add_argument("--top-n", type=int, default=3)
    p.add_argument("--min-validation-score", type=float, default=0.55)
    p.add_argument("--max-allowed-retraction-ratio", type=float, default=0.05)
    args = p.parse_args()

    payload = run_law_validation_runner_v01(
        candidate_registry_jsonl=Path(args.candidate_registry_jsonl),
        out_results_jsonl=Path(args.out_results_jsonl),
        top_n=max(1, int(args.top_n)),
        min_validation_score=float(args.min_validation_score),
        max_allowed_retraction_ratio=float(args.max_allowed_retraction_ratio),
    )
    print(f"law_validation_results_jsonl={args.out_results_jsonl}")
    print(f"law_validation_result_count={payload.get('validation_result_count', 0)}")


if __name__ == "__main__":
    main()
