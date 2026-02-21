from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .constraint_filter import filter_constraints
from .drift_check import compute_drift_signal
from .inference_run import run_inference
from .reasoning_policy import select_reasoning_policy
from .schema import MiniReasonerInput, MiniReasonerOutput, MiniReasonerResult, MiniReasonerScores, ReasoningTraceItem
from .structure_parse import parse_structure


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _internal_scores(
    reasoning_result: Dict[str, Any],
    drift: float,
    normalized_constraints: Dict[str, Any],
    attempts: int,
) -> Dict[str, float]:
    table = reasoning_result.get("structured", {}).get("reasoning_table", {})
    required_coverage = _clamp01(table.get("required_coverage", 0.0))
    forbidden_guard = _clamp01(table.get("forbidden_guard", 0.0))

    coherence = _clamp01(0.45 + 0.35 * required_coverage + 0.20 * forbidden_guard)
    stability = _clamp01(1.0 - min(0.6, drift * 0.8) - (attempts - 1) * 0.08)
    reward_gain = _clamp01(0.40 + 0.40 * required_coverage + 0.20 * (1.0 if normalized_constraints.get("priority") else 0.6))

    return {
        "coherence": round(coherence, 4),
        "drift": round(_clamp01(drift), 4),
        "stability": round(stability, 4),
        "reward_gain": round(reward_gain, 4),
    }


class MiniReasonerCore:
    """
    Mini Reasoner Core v1.0 (minimal)
    """

    def run(self, payload: Dict[str, Any] | MiniReasonerInput) -> Dict[str, Any]:
        input_model = payload if isinstance(payload, MiniReasonerInput) else MiniReasonerInput.model_validate(payload)
        trace: List[ReasoningTraceItem] = []

        structure, structure_trace = parse_structure(
            task=input_model.task,
            constraints=input_model.constraints,
            context=input_model.context,
        )
        trace.append(ReasoningTraceItem(step="structure_parse", detail=" | ".join(structure_trace)))

        normalized_constraints, constraint_trace = filter_constraints(input_model.constraints)
        trace.append(ReasoningTraceItem(step="constraint_filter", detail=" | ".join(constraint_trace)))

        selected_policy, candidates, policy_trace = select_reasoning_policy(
            policy_mode=input_model.meta.policy_mode,
            structure=structure,
            normalized_constraints=normalized_constraints,
        )
        trace.append(ReasoningTraceItem(step="reasoning_policy_select", detail=" | ".join(policy_trace)))

        max_attempts = min(input_model.meta.max_attempts, len(candidates))
        attempts = candidates[:max_attempts]
        if selected_policy not in attempts:
            attempts = [selected_policy] + attempts
            attempts = attempts[:max_attempts]

        best_result: Dict[str, Any] | None = None
        best_scores: Dict[str, float] | None = None
        best_trace_addon: List[ReasoningTraceItem] = []
        best_quality = -1.0
        chosen_policy = selected_policy

        for idx, policy in enumerate(attempts, start=1):
            inference_result, inference_trace = run_inference(
                policy=policy,
                structure=structure,
                normalized_constraints=normalized_constraints,
                context=input_model.context,
            )
            drift, drift_trace = compute_drift_signal(inference_result["structured"], input_model.context)
            internal_scores = _internal_scores(
                reasoning_result=inference_result,
                drift=drift,
                normalized_constraints=normalized_constraints,
                attempts=idx,
            )
            quality = (
                internal_scores["coherence"] * 0.45
                + (1.0 - internal_scores["drift"]) * 0.25
                + internal_scores["stability"] * 0.20
                + internal_scores["reward_gain"] * 0.10
            )

            if quality > best_quality:
                best_quality = quality
                best_result = inference_result
                best_scores = internal_scores
                chosen_policy = policy
                best_trace_addon = [
                    ReasoningTraceItem(step="inference_run", detail=f"attempt={idx} policy={policy} | {' | '.join(inference_trace)}"),
                    ReasoningTraceItem(step="drift_check", detail=f"attempt={idx} | {' | '.join(drift_trace)}"),
                ]

        if best_result is None or best_scores is None:
            best_result = {
                "conclusion": "推論に失敗しました。",
                "explanation": "有効な推論パスを生成できませんでした。",
                "structured": {"error": "no_candidate"},
            }
            best_scores = {"coherence": 0.0, "drift": 1.0, "stability": 0.0, "reward_gain": 0.0}
            best_trace_addon = [
                ReasoningTraceItem(step="inference_run", detail="no_candidate"),
                ReasoningTraceItem(step="drift_check", detail="no_candidate"),
            ]

        trace.extend(best_trace_addon)
        trace.append(ReasoningTraceItem(step="assemble_conclusion", detail=f"chosen_policy={chosen_policy} attempts={len(attempts)}"))

        output = MiniReasonerOutput(
            result=MiniReasonerResult(
                conclusion=best_result["conclusion"],
                explanation=best_result["explanation"],
                structured=best_result["structured"],
            ),
            scores=MiniReasonerScores(**best_scores),
            trace=trace,
            meta={
                "reasoner_version": "v1.0",
                "policy_mode_requested": input_model.meta.policy_mode,
                "policy_mode_selected": chosen_policy,
                "attempts": len(attempts),
            },
        )
        return output.model_dump()


def run_reasoner(payload: Dict[str, Any]) -> Dict[str, Any]:
    return MiniReasonerCore().run(payload)

