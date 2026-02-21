from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

try:
    from .core import run_reasoner
    from .self_audit import build_retry_payload, generate_self_audit
except ImportError:
    from no_stall.minis.reasoner_core.core import run_reasoner
    from no_stall.minis.reasoner_core.self_audit import build_retry_payload, generate_self_audit

try:
    from ..reasoning_log_mini.log_core import save_reasoning_trace, summarize_trace
except ImportError:
    from no_stall.minis.reasoning_log_mini.log_core import save_reasoning_trace, summarize_trace

try:
    from ..reasoning_log_mini.evaluation import compute_core_score_v1, judge_core_score_v1
except ImportError:
    from no_stall.minis.reasoning_log_mini.evaluation import compute_core_score_v1, judge_core_score_v1


def _build_reasoning_log_payload(
    input_payload: Dict[str, Any],
    reasoner_output: Dict[str, Any],
    stage: str = "initial",
    run_id: str | None = None,
) -> Dict[str, Any]:
    meta = reasoner_output.get("meta", {}) if isinstance(reasoner_output.get("meta"), dict) else {}
    result = reasoner_output.get("result", {}) if isinstance(reasoner_output.get("result"), dict) else {}
    scores = reasoner_output.get("scores", {}) if isinstance(reasoner_output.get("scores"), dict) else {}
    trace = reasoner_output.get("trace", [])

    decision = f"policy={meta.get('policy_mode_selected', 'unknown')}"
    outcome = result.get("conclusion", "")

    return {
        "mini": "MiniReasonerCore",
        "task": "reasoner_run",
        "input": input_payload,
        "decision": decision,
        "outcome": outcome,
        "result": result,
        "scores": scores,
        "reasoning_trace": trace if isinstance(trace, list) else [],
        "context": {
            "reasoner_version": meta.get("reasoner_version", "v1.0"),
            "policy_mode_requested": meta.get("policy_mode_requested"),
            "policy_mode_selected": meta.get("policy_mode_selected"),
            "policy_source": _extract_policy_source(input_payload),
            "attempts": meta.get("attempts"),
            "fallback_used": False,
            "run_stage": stage,
            "run_id": run_id,
            "logged_at": datetime.now(timezone.utc).isoformat(),
        },
    }


def _extract_policy_source(input_payload: Dict[str, Any]) -> str:
    audit = input_payload.get("audit_note", {}) if isinstance(input_payload.get("audit_note"), dict) else {}
    source = audit.get("policy_source")
    return str(source) if source else "none"


def _derive_judgement_from_result(reasoner_output: Dict[str, Any]) -> Dict[str, Any]:
    scores = reasoner_output.get("scores", {}) if isinstance(reasoner_output.get("scores"), dict) else {}
    if not scores:
        return {"core_score": None, "judgement": "unknown"}

    try:
        normalized = {
            "coherence": float(scores.get("coherence", 0.0)),
            "drift": float(scores.get("drift", 1.0)),
            "stability": float(scores.get("stability", 0.0)),
            "reward_gain": float(scores.get("reward_gain", 0.0)),
        }
        core_score = round(compute_core_score_v1(normalized), 4)
        judgement = judge_core_score_v1(core_score)
        return {"core_score": core_score, "judgement": judgement}
    except (TypeError, ValueError):
        return {"core_score": None, "judgement": "unknown"}


def _save_with_meta(
    payload: Dict[str, Any],
    reasoner_output: Dict[str, Any],
    stage: str,
    run_id: str,
) -> Dict[str, Any]:
    eval_meta = _derive_judgement_from_result(reasoner_output)
    log_payload = _build_reasoning_log_payload(payload, reasoner_output, stage=stage, run_id=run_id)
    log_file = save_reasoning_trace(log_payload)
    log_summary = summarize_trace(log_payload)
    return {
        "status": "ok" if log_file is not None else "error",
        "summary": log_summary,
        "log_file": str(log_file) if log_file is not None else None,
        "logged": log_file is not None,
        "core_score": eval_meta["core_score"],
        "judgement": eval_meta["judgement"],
    }


def run_and_log(payload: Dict[str, Any]) -> Dict[str, Any]:
    run_id = uuid.uuid4().hex[:12]
    reasoner_output = run_reasoner(payload)
    initial_log = _save_with_meta(payload, reasoner_output, stage="initial", run_id=run_id)

    if initial_log.get("judgement") in {"retry", "failure"}:
        audit = generate_self_audit(payload, reasoner_output)
        retry_payload = build_retry_payload(payload, audit)
        retry_output = run_reasoner(retry_payload)
        retry_log = _save_with_meta(retry_payload, retry_output, stage="self_audit_retry", run_id=run_id)

        return {
            "result": retry_output,
            "log": retry_log,
            "self_audit": audit,
            "initial": {
                "result": reasoner_output,
                "log": initial_log,
            },
        }

    return {"result": reasoner_output, "log": initial_log}


def run_and_log_json(payload_json: str) -> str:
    payload = json.loads(payload_json)
    return json.dumps(run_and_log(payload), ensure_ascii=False)
