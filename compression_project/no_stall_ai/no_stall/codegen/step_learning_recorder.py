from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping
import json

from no_stall_ai.no_stall.codegen.step_patch_xp import update_xp_state
from no_stall_ai.no_stall.codegen.lambda_seq_xp import update_lambda_seq_xp
from no_stall_ai.no_stall.codegen.beta_seq_xp import update_beta_seq_xp
from no_stall_ai.no_stall.codegen.beta_seq_meta import update_beta_seq_meta
from no_stall_ai.no_stall.codegen.beta_seq_hyper_meta import (
    resolve_hyper_params,
    update_beta_seq_hyper_meta,
)
from no_stall_ai.no_stall.codegen.step_sequence_recorder import record_step_sequence_event
from no_stall_ai.no_stall.codegen.step_interaction_graph import record_step_interaction_event
from no_stall_ai.no_stall.codegen.interaction_gamma_xp import update_interaction_gamma_xp
from no_stall_ai.no_stall.codegen.interaction_gamma_hyper_meta import (
    resolve_interaction_gamma_hyper_params,
    update_interaction_gamma_hyper_meta,
)
from no_stall_ai.no_stall.codegen.interaction_gamma_reward_meta import (
    resolve_interaction_gamma_reward_gains,
    update_interaction_gamma_reward_meta,
)
from no_stall_ai.no_stall.codegen.interaction_gamma_reward_hyper import (
    resolve_interaction_gamma_reward_hyper,
    update_interaction_gamma_reward_hyper,
)
from no_stall_ai.no_stall.codegen.distribution_xp_learning import (
    compute_distribution_reward,
    compute_xp_based_distribution_boost,
    load_distribution_xp,
    save_distribution_xp,
)
from no_stall_ai.no_stall.codegen.distribution_xp_adaptation import (
    apply_xp_adaptation,
    compute_xp_alpha,
    compute_xp_decay,
)
from no_stall_ai.no_stall.codegen.xp_stability_gate import (
    compute_xp_stability,
    gate_xp_alpha,
    gate_xp_boost,
    gate_xp_decay,
)
from no_stall_ai.no_stall.codegen.xp_regime_classifier import (
    classify_xp_regime,
)
from no_stall_ai.no_stall.codegen.meta_policy_cross_influence import (
    apply_cross_influence_to_xp,
    compute_cross_xp_influence,
    gate_cross_influence,
)
from no_stall_ai.no_stall.codegen.meta_policy_mode_router import (
    compute_mode_bias_from_coherence,
    compute_mode_bias_from_self_audit,
    compute_mode_bias,
    route_mode_bias_to_step_mode,
)
from no_stall_ai.no_stall.codegen.meta_policy_coherence_audit import (
    classify_meta_policy_coherence_state,
    classify_meta_policy_self_audit_state,
    compute_meta_policy_coherence_influence,
    compute_meta_policy_coherence_score,
)
from no_stall_ai.no_stall.codegen.meta_policy_optimizer import (
    apply_meta_policy_update,
    compute_meta_policy_loss,
    compute_meta_policy_update,
    extract_meta_policy_parameters,
)
from no_stall_ai.no_stall.codegen.meta_policy_optimizer_stability import (
    apply_coherence_anchor,
    compute_optimizer_stability_metrics,
    load_recent_optimizer_history,
)
from no_stall_ai.no_stall.codegen.meta_policy_optimizer_coupling import (
    optimizer_coupling_payload,
)
from no_stall_ai.no_stall.codegen.meta_policy_optimizer_convergence import (
    convergence_payload,
)
from no_stall_ai.no_stall.codegen.meta_policy_evolution_trigger_learning import (
    compute_evolution_reward,
    compute_evolved_trigger,
    load_evolution_xp,
    save_evolution_xp,
    update_evolution_trigger_xp,
)


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _normalize_failure_type(
    *,
    success: bool,
    output_schema_ok: bool,
    constraint_violations: list[str],
    mini_error: str | None,
    safe_fallback_used: bool,
) -> str:
    if success:
        return "none"
    if mini_error:
        return "mini_exception"
    if not output_schema_ok:
        return "output_schema_mismatch"
    if constraint_violations:
        return "constraint_violation"
    if safe_fallback_used:
        return "mini_invalid_output"
    return "unknown"


def _as_float_dict(value: Any) -> dict[str, float]:
    if not isinstance(value, Mapping):
        return {}
    out: dict[str, float] = {}
    for k, v in value.items():
        fv = _safe_float(v)
        if fv is None:
            continue
        out[str(k)] = fv
    return out


def _as_any_dict(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


def _resolve_kernel_snapshot(kernel_snapshot: Any) -> dict[str, Any]:
    if isinstance(kernel_snapshot, Mapping):
        return dict(kernel_snapshot)
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_recommender import get_latest_recommendation
        from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state

        rec = get_latest_recommendation() or {}
        state = load_state()
        xp_field = dict((state or {}).get("xp_field", {}) or {})
        return {
            "law_bias": dict(rec.get("law_bias", {}) or {}),
            "rule": rec.get("rule", ""),
            "constraints": dict(rec.get("constraints", {}) or {}),
            "reward_detail_mix": dict(xp_field.get("reward_detail_mix", {}) or {}),
        }
    except Exception:
        return {}


def record_step_learning_event(
    *,
    node: str,
    mini_id: str,
    strategy_mode: str,
    structure_route: list[str],
    input_schema_ok: bool,
    output_schema_ok: bool,
    constraint_violations: list[str],
    success: bool,
    raw_output: Any,
    safe_fallback_used: bool,
    metrics: Mapping[str, Any] | None = None,
    out_dir: str | Path = "nostall_os/parallel_logs",
    mini_error: str | None = None,
    router_dominant_cause: str | None = None,
    router_mode: str | None = None,
    router_confidence: Any = None,
    patch_strategy: str | None = None,
    patch_applied: bool | None = None,
    lambda_seq_used: Any = None,
    beta_mode_used: Any = None,
    beta_cause_used: Any = None,
    base_beta_mode_used: Any = None,
    base_beta_cause_used: Any = None,
    beta_gain_mode_used: Any = None,
    beta_gain_cause_used: Any = None,
    alpha_mode_used: Any = None,
    decay_mode_used: Any = None,
    alpha_cause_used: Any = None,
    decay_cause_used: Any = None,
    gamma_mode_used: Any = None,
    gamma_cause_used: Any = None,
    gamma_final_used: Any = None,
    gamma_alpha_mode_used: Any = None,
    gamma_decay_mode_used: Any = None,
    gamma_alpha_cause_used: Any = None,
    gamma_decay_cause_used: Any = None,
    gamma_reward_success_used: Any = None,
    gamma_reward_failure_used: Any = None,
    gamma_reward_drift_used: Any = None,
    gamma_reward_violation_used: Any = None,
    reward_alpha_success_used: Any = None,
    reward_decay_success_used: Any = None,
    reward_alpha_failure_used: Any = None,
    reward_decay_failure_used: Any = None,
    reward_alpha_drift_used: Any = None,
    reward_decay_drift_used: Any = None,
    reward_alpha_violation_used: Any = None,
    reward_decay_violation_used: Any = None,
    fusion_mode_used: Any = None,
    fusion_cause_used: Any = None,
    fusion_terms_used: Any = None,
    fusion_prior_used: Any = None,
    fusion_transition_prior_used: Any = None,
    fusion_stability_index: Any = None,
    fusion_stable_pattern_prior_used: Any = None,
    fusion_stable_pattern_top_id: Any = None,
    fusion_stable_pattern_temporal_weight: Any = None,
    fusion_stable_pattern_final_prior: Any = None,
    fusion_stable_pattern_drift: Any = None,
    fusion_stable_pattern_forecast: Any = None,
    fusion_stable_pattern_forecast_prior_raw: Any = None,
    fusion_forecast_stability_index: Any = None,
    fusion_stable_pattern_forecast_prior_used: Any = None,
    fusion_global_stability: Any = None,
    fusion_global_stability_class: Any = None,
    fusion_propagation_bias: Any = None,
    fusion_score_after_propagation: Any = None,
    fusion_mini_policy_bias: Any = None,
    fusion_step_policy_bias: Any = None,
    fusion_mode_bias: Any = None,
    fusion_score_after_policy_distribution: Any = None,
    fusion_propagation_temporal_weight: Any = None,
    fusion_mini_policy_bias_final: Any = None,
    fusion_step_policy_bias_final: Any = None,
    fusion_mode_policy_bias_final: Any = None,
    fusion_distribution_reward: Any = None,
    fusion_distribution_xp: Any = None,
    fusion_distribution_xp_boost: Any = None,
    fusion_score_after_distribution_xp: Any = None,
    fusion_distribution_xp_alpha: Any = None,
    fusion_distribution_xp_decay: Any = None,
    fusion_distribution_xp_alpha_gated: Any = None,
    fusion_distribution_xp_decay_gated: Any = None,
    fusion_distribution_xp_boost_gated: Any = None,
    fusion_distribution_xp_alpha_regime: Any = None,
    fusion_distribution_xp_decay_regime: Any = None,
    fusion_distribution_xp_boost_regime: Any = None,
    fusion_distribution_xp_adapted: Any = None,
    fusion_xp_stability_index: Any = None,
    fusion_distribution_xp_variance: Any = None,
    fusion_xp_regime: Any = None,
    fusion_xp_regime_alpha_factor: Any = None,
    fusion_xp_regime_decay_factor: Any = None,
    fusion_xp_regime_boost_factor: Any = None,
    fusion_score_after_distribution_xp_adapted: Any = None,
    fusion_score_after_xp_stability_gate: Any = None,
    fusion_score_after_xp_regime: Any = None,
    meta_policy_fingerprint: Any = None,
    meta_policy_vector: Any = None,
    meta_policy_regime_tag: Any = None,
    meta_policy_drift: Any = None,
    meta_policy_regime: Any = None,
    meta_policy_stability_score: Any = None,
    meta_policy_transitions: Any = None,
    meta_policy_phase: Any = None,
    meta_policy_transition_intensity: Any = None,
    meta_policy_stability_index: Any = None,
    meta_policy_forecast_next_transition_prob: Any = None,
    meta_policy_forecast_type: Any = None,
    meta_policy_forecast_horizon: Any = None,
    meta_policy_global_forecast_score: Any = None,
    meta_policy_influence_raw: Any = None,
    meta_policy_influence_scale: Any = None,
    meta_policy_influence_distribution: Any = None,
    meta_policy_influence_score: Any = None,
    score_after_meta_policy_influence: Any = None,
    meta_policy_cross_xp_influence_raw: Any = None,
    meta_policy_cross_xp_influence_gated: Any = None,
    xp_alpha_after_meta_policy: Any = None,
    xp_decay_after_meta_policy: Any = None,
    xp_boost_after_meta_policy: Any = None,
    score_after_meta_policy_cross_xp: Any = None,
    meta_policy_mode_bias: Any = None,
    meta_policy_mode_adjusted: Any = None,
    mode_after_meta_policy: Any = None,
    score_after_meta_policy_mode: Any = None,
    meta_policy_mode_bias_coherence: Any = None,
    meta_policy_mode_bias_self_audit: Any = None,
    meta_policy_mode_bias_v0_9: Any = None,
    mode_after_meta_policy_v0_9: Any = None,
    score_after_meta_policy_v0_9: Any = None,
    meta_policy_coherence_score: Any = None,
    meta_policy_coherence_state: Any = None,
    meta_policy_self_audit_state: Any = None,
    meta_policy_coherence_influence: Any = None,
    score_after_meta_policy_coherence: Any = None,
    meta_policy_optimizer_loss: Any = None,
    meta_policy_vector_after_opt: Any = None,
    meta_policy_optimizer_update_norm: Any = None,
    meta_policy_optimizer_param_norm: Any = None,
    score_after_meta_policy_optimizer: Any = None,
    smoothed_grad_norm: Any = None,
    smoothed_update_norm: Any = None,
    smoothed_param_norm: Any = None,
    effective_lr: Any = None,
    coherence_correction_mag: Any = None,
    optimizer_stability_state: Any = None,
    score_after_optimizer_v1_1: Any = None,
    optimizer_mode_v1_2: Any = None,
    optimizer_direction_bias_v1_2: Any = None,
    optimizer_coupling_effect_v1_2: Any = None,
    score_after_optimizer_v1_2: Any = None,
    meta_policy_stability_feedback_v1_2: Any = None,
    meta_policy_convergence_index: Any = None,
    meta_policy_convergence_class: Any = None,
    optimizer_convergence_correction: Any = None,
    effective_lr_v1_3: Any = None,
    momentum_v1_3: Any = None,
    decay_v1_3: Any = None,
    score_after_optimizer_v1_3: Any = None,
    evolution_reward: Any = None,
    evolution_trigger_xp: Any = None,
    evolution_trigger_raw: Any = None,
    evolution_trigger_adjustment: Any = None,
    evolution_trigger_final: Any = None,
    score_after_evolution_trigger_learning: Any = None,
    kernel_snapshot: Any = None,
    patch_xp_path: str | Path = "nostall_os/state/step_patch_strategy_xp.json",
    sequence_state_path: str | Path = "nostall_os/state/step_sequence_state.json",
    lambda_xp_path: str | Path = "nostall_os/state/lambda_seq_xp.json",
    beta_xp_path: str | Path = "nostall_os/state/beta_seq_xp.json",
    beta_meta_path: str | Path = "nostall_os/state/beta_seq_meta.json",
    beta_hyper_path: str | Path = "nostall_os/state/beta_seq_hyper_xp.json",
    interaction_state_path: str | Path = "nostall_os/state/step_interaction_graph.json",
    interaction_gamma_xp_path: str | Path = "nostall_os/state/interaction_gamma_xp.json",
    interaction_gamma_hyper_path: str | Path = "nostall_os/state/interaction_gamma_hyper_xp.json",
    interaction_gamma_reward_meta_path: str | Path = "nostall_os/state/interaction_gamma_reward_meta.json",
    interaction_gamma_reward_hyper_path: str | Path = "nostall_os/state/interaction_gamma_reward_hyper.json",
    distribution_xp_path: str | Path = "nostall_os/state/distribution_xp_learning.json",
    evolution_trigger_xp_path: str | Path = "nostall_os/state/meta_policy_evolution_trigger_xp.json",
) -> dict[str, Any]:
    timestamp = datetime.now(timezone.utc).isoformat()
    m = dict(metrics or {})
    resolved_kernel_snapshot = _resolve_kernel_snapshot(kernel_snapshot)
    kernel_law_bias_used = _as_float_dict(resolved_kernel_snapshot.get("law_bias"))
    kernel_rule_selected = str(resolved_kernel_snapshot.get("rule") or "")
    kernel_constraints_applied = _as_any_dict(resolved_kernel_snapshot.get("constraints"))
    kernel_reward_signal = _as_float_dict(resolved_kernel_snapshot.get("reward_detail_mix"))
    event = {
        "node": str(node or ""),
        "mini_id": str(mini_id or ""),
        "strategy_mode": str(strategy_mode or ""),
        "structure_route": [str(x) for x in structure_route if str(x)],
        "input_schema_ok": bool(input_schema_ok),
        "output_schema_ok": bool(output_schema_ok),
        "constraint_violations": [str(x) for x in constraint_violations if str(x)],
        "success": bool(success),
        "failure_type": _normalize_failure_type(
            success=bool(success),
            output_schema_ok=bool(output_schema_ok),
            constraint_violations=[str(x) for x in constraint_violations if str(x)],
            mini_error=mini_error,
            safe_fallback_used=bool(safe_fallback_used),
        ),
        "raw_output": str(raw_output)[:1000],
        "safe_fallback_used": bool(safe_fallback_used),
        "router_dominant_cause": str(router_dominant_cause or "unknown"),
        "router_mode": str(router_mode or ""),
        "router_confidence": _safe_float(router_confidence),
        "patch_strategy": str(patch_strategy or "none"),
        "patch_applied": bool(patch_applied) if patch_applied is not None else False,
        "lambda_seq_used": _safe_float(lambda_seq_used),
        "beta_mode_used": _safe_float(beta_mode_used),
        "beta_cause_used": _safe_float(beta_cause_used),
        "base_beta_mode_used": _safe_float(base_beta_mode_used),
        "base_beta_cause_used": _safe_float(base_beta_cause_used),
        "beta_gain_mode_used": _safe_float(beta_gain_mode_used),
        "beta_gain_cause_used": _safe_float(beta_gain_cause_used),
        "alpha_mode_used": _safe_float(alpha_mode_used),
        "decay_mode_used": _safe_float(decay_mode_used),
        "alpha_cause_used": _safe_float(alpha_cause_used),
        "decay_cause_used": _safe_float(decay_cause_used),
        "gamma_mode_used": _safe_float(gamma_mode_used),
        "gamma_cause_used": _safe_float(gamma_cause_used),
        "gamma_final_used": _safe_float(gamma_final_used),
        "gamma_alpha_mode_used": _safe_float(gamma_alpha_mode_used),
        "gamma_decay_mode_used": _safe_float(gamma_decay_mode_used),
        "gamma_alpha_cause_used": _safe_float(gamma_alpha_cause_used),
        "gamma_decay_cause_used": _safe_float(gamma_decay_cause_used),
        "gamma_reward_success_used": _safe_float(gamma_reward_success_used),
        "gamma_reward_failure_used": _safe_float(gamma_reward_failure_used),
        "gamma_reward_drift_used": _safe_float(gamma_reward_drift_used),
        "gamma_reward_violation_used": _safe_float(gamma_reward_violation_used),
        "reward_alpha_success_used": _safe_float(reward_alpha_success_used),
        "reward_decay_success_used": _safe_float(reward_decay_success_used),
        "reward_alpha_failure_used": _safe_float(reward_alpha_failure_used),
        "reward_decay_failure_used": _safe_float(reward_decay_failure_used),
        "reward_alpha_drift_used": _safe_float(reward_alpha_drift_used),
        "reward_decay_drift_used": _safe_float(reward_decay_drift_used),
        "reward_alpha_violation_used": _safe_float(reward_alpha_violation_used),
        "reward_decay_violation_used": _safe_float(reward_decay_violation_used),
        "fusion_mode_used": str(fusion_mode_used or ""),
        "fusion_cause_used": str(fusion_cause_used or ""),
        "fusion_terms_used": str(fusion_terms_used or ""),
        "fusion_prior_used": _safe_float(fusion_prior_used),
        "fusion_transition_prior_used": _safe_float(fusion_transition_prior_used),
        "fusion_stability_index": _safe_float(fusion_stability_index),
        "fusion_stable_pattern_prior_used": _safe_float(fusion_stable_pattern_prior_used),
        "fusion_stable_pattern_top_id": str(fusion_stable_pattern_top_id or ""),
        "fusion_stable_pattern_temporal_weight": _safe_float(fusion_stable_pattern_temporal_weight),
        "fusion_stable_pattern_final_prior": _safe_float(fusion_stable_pattern_final_prior),
        "fusion_stable_pattern_drift": _safe_float(fusion_stable_pattern_drift),
        "fusion_stable_pattern_forecast": _safe_float(fusion_stable_pattern_forecast),
        "fusion_stable_pattern_forecast_prior_raw": _safe_float(
            fusion_stable_pattern_forecast_prior_raw
        ),
        "fusion_forecast_stability_index": _safe_float(fusion_forecast_stability_index),
        "fusion_stable_pattern_forecast_prior_used": _safe_float(
            fusion_stable_pattern_forecast_prior_used
        ),
        "fusion_global_stability": _safe_float(fusion_global_stability),
        "fusion_global_stability_class": str(fusion_global_stability_class or ""),
        "fusion_propagation_bias": _safe_float(fusion_propagation_bias),
        "fusion_score_after_propagation": _safe_float(fusion_score_after_propagation),
        "fusion_mini_policy_bias": _safe_float(fusion_mini_policy_bias),
        "fusion_step_policy_bias": _safe_float(fusion_step_policy_bias),
        "fusion_mode_bias": _safe_float(fusion_mode_bias),
        "fusion_score_after_policy_distribution": _safe_float(
            fusion_score_after_policy_distribution
        ),
        "fusion_propagation_temporal_weight": _safe_float(fusion_propagation_temporal_weight),
        "fusion_mini_policy_bias_final": _safe_float(fusion_mini_policy_bias_final),
        "fusion_step_policy_bias_final": _safe_float(fusion_step_policy_bias_final),
        "fusion_mode_policy_bias_final": _safe_float(fusion_mode_policy_bias_final),
        "fusion_distribution_reward": _safe_float(fusion_distribution_reward),
        "fusion_distribution_xp": _safe_float(fusion_distribution_xp),
        "fusion_distribution_xp_boost": _safe_float(fusion_distribution_xp_boost),
        "fusion_score_after_distribution_xp": _safe_float(fusion_score_after_distribution_xp),
        "fusion_distribution_xp_alpha": _safe_float(fusion_distribution_xp_alpha),
        "fusion_distribution_xp_decay": _safe_float(fusion_distribution_xp_decay),
        "fusion_distribution_xp_alpha_gated": _safe_float(fusion_distribution_xp_alpha_gated),
        "fusion_distribution_xp_decay_gated": _safe_float(fusion_distribution_xp_decay_gated),
        "fusion_distribution_xp_boost_gated": _safe_float(fusion_distribution_xp_boost_gated),
        "fusion_distribution_xp_alpha_regime": _safe_float(fusion_distribution_xp_alpha_regime),
        "fusion_distribution_xp_decay_regime": _safe_float(fusion_distribution_xp_decay_regime),
        "fusion_distribution_xp_boost_regime": _safe_float(fusion_distribution_xp_boost_regime),
        "fusion_distribution_xp_adapted": _safe_float(fusion_distribution_xp_adapted),
        "fusion_xp_stability_index": _safe_float(fusion_xp_stability_index),
        "fusion_distribution_xp_variance": _safe_float(fusion_distribution_xp_variance),
        "fusion_xp_regime": str(fusion_xp_regime or ""),
        "fusion_xp_regime_alpha_factor": _safe_float(fusion_xp_regime_alpha_factor),
        "fusion_xp_regime_decay_factor": _safe_float(fusion_xp_regime_decay_factor),
        "fusion_xp_regime_boost_factor": _safe_float(fusion_xp_regime_boost_factor),
        "fusion_score_after_distribution_xp_adapted": _safe_float(
            fusion_score_after_distribution_xp_adapted
        ),
        "fusion_score_after_xp_stability_gate": _safe_float(fusion_score_after_xp_stability_gate),
        "fusion_score_after_xp_regime": _safe_float(fusion_score_after_xp_regime),
        "meta_policy_fingerprint": dict(meta_policy_fingerprint or {}),
        "meta_policy_vector": list(meta_policy_vector or []),
        "meta_policy_regime_tag": str(meta_policy_regime_tag or ""),
        "meta_policy_drift": dict(meta_policy_drift or {}),
        "meta_policy_regime": str(meta_policy_regime or ""),
        "meta_policy_stability_score": _safe_float(meta_policy_stability_score),
        "meta_policy_transitions": dict(meta_policy_transitions or {"transition_points": []}),
        "meta_policy_phase": str(meta_policy_phase or ""),
        "meta_policy_transition_intensity": dict(
            meta_policy_transition_intensity
            or {"transition_rate": 0.0, "avg_transition_strength": 0.0, "phase_histogram": {}}
        ),
        "meta_policy_stability_index": _safe_float(meta_policy_stability_index),
        "meta_policy_forecast_next_transition_prob": _safe_float(
            meta_policy_forecast_next_transition_prob
        ),
        "meta_policy_forecast_type": str(meta_policy_forecast_type or ""),
        "meta_policy_forecast_horizon": int(_safe_float(meta_policy_forecast_horizon) or 0),
        "meta_policy_global_forecast_score": _safe_float(meta_policy_global_forecast_score),
        "meta_policy_influence_raw": _safe_float(meta_policy_influence_raw),
        "meta_policy_influence_scale": _safe_float(meta_policy_influence_scale),
        "meta_policy_influence_distribution": (
            dict(meta_policy_influence_distribution)
            if isinstance(meta_policy_influence_distribution, Mapping)
            else {"mini_policy_bias": 0.0, "step_policy_bias": 0.0, "mode_bias": 0.0}
        ),
        "meta_policy_influence_score": _safe_float(meta_policy_influence_score),
        "score_after_meta_policy_influence": _safe_float(score_after_meta_policy_influence),
        "meta_policy_cross_xp_influence_raw": _safe_float(meta_policy_cross_xp_influence_raw),
        "meta_policy_cross_xp_influence_gated": _safe_float(meta_policy_cross_xp_influence_gated),
        "xp_alpha_after_meta_policy": _safe_float(xp_alpha_after_meta_policy),
        "xp_decay_after_meta_policy": _safe_float(xp_decay_after_meta_policy),
        "xp_boost_after_meta_policy": _safe_float(xp_boost_after_meta_policy),
        "score_after_meta_policy_cross_xp": _safe_float(score_after_meta_policy_cross_xp),
        "meta_policy_mode_bias": _safe_float(meta_policy_mode_bias),
        "meta_policy_mode_adjusted": (
            dict(meta_policy_mode_adjusted)
            if isinstance(meta_policy_mode_adjusted, Mapping)
            else {"mode_after_meta_policy": str(mode_after_meta_policy or "")}
        ),
        "mode_after_meta_policy": str(mode_after_meta_policy or ""),
        "score_after_meta_policy_mode": _safe_float(score_after_meta_policy_mode),
        "meta_policy_mode_bias_coherence": _safe_float(meta_policy_mode_bias_coherence),
        "meta_policy_mode_bias_self_audit": _safe_float(meta_policy_mode_bias_self_audit),
        "meta_policy_mode_bias_v0_9": _safe_float(meta_policy_mode_bias_v0_9),
        "mode_after_meta_policy_v0_9": str(mode_after_meta_policy_v0_9 or ""),
        "score_after_meta_policy_v0_9": _safe_float(score_after_meta_policy_v0_9),
        "meta_policy_coherence_score": _safe_float(meta_policy_coherence_score),
        "meta_policy_coherence_state": str(meta_policy_coherence_state or ""),
        "meta_policy_self_audit_state": str(meta_policy_self_audit_state or ""),
        "meta_policy_coherence_influence": _safe_float(meta_policy_coherence_influence),
        "score_after_meta_policy_coherence": _safe_float(score_after_meta_policy_coherence),
        "meta_policy_optimizer_loss": _safe_float(meta_policy_optimizer_loss),
        "meta_policy_vector_after_opt": list(meta_policy_vector_after_opt or []),
        "meta_policy_optimizer_update_norm": _safe_float(meta_policy_optimizer_update_norm),
        "meta_policy_optimizer_param_norm": _safe_float(meta_policy_optimizer_param_norm),
        "score_after_meta_policy_optimizer": _safe_float(score_after_meta_policy_optimizer),
        "smoothed_grad_norm": _safe_float(smoothed_grad_norm),
        "smoothed_update_norm": _safe_float(smoothed_update_norm),
        "smoothed_param_norm": _safe_float(smoothed_param_norm),
        "effective_lr": _safe_float(effective_lr),
        "coherence_correction_mag": _safe_float(coherence_correction_mag),
        "optimizer_stability_state": str(optimizer_stability_state or ""),
        "score_after_optimizer_v1_1": _safe_float(score_after_optimizer_v1_1),
        "optimizer_mode_v1_2": str(optimizer_mode_v1_2 or ""),
        "optimizer_direction_bias_v1_2": _safe_float(optimizer_direction_bias_v1_2),
        "optimizer_coupling_effect_v1_2": _safe_float(optimizer_coupling_effect_v1_2),
        "score_after_optimizer_v1_2": _safe_float(score_after_optimizer_v1_2),
        "meta_policy_stability_feedback_v1_2": _safe_float(meta_policy_stability_feedback_v1_2),
        "meta_policy_convergence_index": _safe_float(meta_policy_convergence_index),
        "meta_policy_convergence_class": str(meta_policy_convergence_class or ""),
        "optimizer_convergence_correction": _safe_float(optimizer_convergence_correction),
        "effective_lr_v1_3": _safe_float(effective_lr_v1_3),
        "momentum_v1_3": _safe_float(momentum_v1_3),
        "decay_v1_3": _safe_float(decay_v1_3),
        "score_after_optimizer_v1_3": _safe_float(score_after_optimizer_v1_3),
        "evolution_reward": _safe_float(evolution_reward),
        "evolution_trigger_xp": _safe_float(evolution_trigger_xp),
        "evolution_trigger_raw": _safe_float(evolution_trigger_raw),
        "evolution_trigger_adjustment": _safe_float(evolution_trigger_adjustment),
        "evolution_trigger_final": _safe_float(evolution_trigger_final),
        "score_after_evolution_trigger_learning": _safe_float(score_after_evolution_trigger_learning),
        "kernel_law_bias_used": kernel_law_bias_used,
        "kernel_rule_selected": kernel_rule_selected,
        "kernel_constraints_applied": kernel_constraints_applied,
        "kernel_reward_signal": kernel_reward_signal,
        "timestamp": timestamp,
        "metrics": {
            "sigma_before": _safe_float(m.get("sigma_before")),
            "sigma_after": _safe_float(m.get("sigma_after")),
            "law_score": _safe_float(m.get("law_score")),
            "cost": _safe_float(m.get("cost")),
            "drift_after": _safe_float(m.get("drift_after")),
        },
    }
    if mini_error:
        event["mini_error"] = str(mini_error)[:500]

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    strategy_name = str(event.get("patch_strategy") or "").strip()
    if strategy_name and strategy_name != "none":
        update_xp_state(
            strategy=strategy_name,
            success=bool(event.get("success")),
            path=Path(patch_xp_path),
        )

    prev_distribution_xp = (
        _safe_float(event.get("fusion_distribution_xp"))
        if event.get("fusion_distribution_xp") is not None
        else load_distribution_xp(Path(distribution_xp_path))
    )
    prev_distribution_xp = float(prev_distribution_xp or 0.0)
    score_after_policy = _safe_float(event.get("fusion_score_after_policy_distribution")) or 0.0
    score_after_distribution = _safe_float(event.get("fusion_score_after_distribution_xp")) or score_after_policy
    score_delta_distribution = float(score_after_distribution - score_after_policy)
    distribution_reward = compute_distribution_reward(bool(event.get("success")), score_delta_distribution)
    global_stability = _safe_float(event.get("fusion_global_stability")) or 0.0
    drift = _safe_float(event.get("metrics", {}).get("drift_after")) or 0.0
    forecast_stability = _safe_float(event.get("fusion_forecast_stability_index")) or 0.0
    volatility = max(0.0, 1.0 - forecast_stability)
    distribution_xp_alpha = compute_xp_alpha(global_stability, drift, volatility)
    distribution_xp_decay = compute_xp_decay(global_stability, forecast_stability)
    xp_variance = _safe_float(event.get("fusion_distribution_xp_variance"))
    if xp_variance is None:
        xp_variance = (float(prev_distribution_xp - (_safe_float(event.get("fusion_distribution_xp")) or 0.0))) ** 2
    xp_stability_index = compute_xp_stability(
        {
            "global_stability": global_stability,
            "drift": abs(drift),
            "forecast_stability": forecast_stability,
            "volatility": volatility,
            "xp_variance": xp_variance,
        }
    )
    distribution_xp_alpha_gated = gate_xp_alpha(distribution_xp_alpha, xp_stability_index)
    distribution_xp_decay_gated = gate_xp_decay(distribution_xp_decay, xp_stability_index)
    xp_regime_meta = classify_xp_regime(
        global_stability=global_stability,
        drift=drift,
        volatility=volatility,
        xp_stability_index=xp_stability_index,
        forecast_stability=forecast_stability,
    )
    xp_regime = str(xp_regime_meta.get("regime", "C"))
    xp_regime_alpha_factor = float(xp_regime_meta.get("alpha_factor", 1.0))
    xp_regime_decay_factor = float(xp_regime_meta.get("decay_factor", 1.0))
    xp_regime_boost_factor = float(xp_regime_meta.get("boost_factor", 1.0))
    distribution_xp_alpha_regime = distribution_xp_alpha_gated * xp_regime_alpha_factor
    distribution_xp_decay_regime = distribution_xp_decay_gated * xp_regime_decay_factor
    distribution_xp = apply_xp_adaptation(
        prev_distribution_xp,
        distribution_reward,
        distribution_xp_alpha_regime,
        distribution_xp_decay_regime,
    )
    save_distribution_xp(Path(distribution_xp_path), distribution_xp)
    distribution_xp_boost = compute_xp_based_distribution_boost(distribution_xp)
    distribution_xp_boost_gated = gate_xp_boost(distribution_xp_boost, xp_stability_index)
    distribution_xp_boost_regime = distribution_xp_boost_gated * xp_regime_boost_factor
    meta_phase = str(event.get("meta_policy_phase") or "")
    meta_stability_index = _safe_float(event.get("meta_policy_stability_index")) or 0.0
    meta_drift = _safe_float((event.get("meta_policy_drift") or {}).get("avg_drift")) or 0.0
    cross_raw = compute_cross_xp_influence(
        meta_policy_phase=meta_phase,
        drift=meta_drift,
        stability=meta_stability_index,
    )
    cross_gated = cross_raw * gate_cross_influence(xp_stability_index)
    cross_xp = apply_cross_influence_to_xp(
        alpha=distribution_xp_alpha_regime,
        decay=distribution_xp_decay_regime,
        boost=distribution_xp_boost_regime,
        cross=cross_gated,
    )
    event["fusion_distribution_reward"] = distribution_reward
    event["fusion_distribution_xp"] = distribution_xp
    event["fusion_distribution_xp_boost"] = distribution_xp_boost
    event["fusion_distribution_xp_alpha"] = distribution_xp_alpha
    event["fusion_distribution_xp_decay"] = distribution_xp_decay
    event["fusion_distribution_xp_alpha_gated"] = distribution_xp_alpha_gated
    event["fusion_distribution_xp_decay_gated"] = distribution_xp_decay_gated
    event["fusion_distribution_xp_boost_gated"] = distribution_xp_boost_gated
    event["fusion_distribution_xp_alpha_regime"] = float(
        cross_xp.get("alpha", distribution_xp_alpha_regime)
    )
    event["fusion_distribution_xp_decay_regime"] = float(
        cross_xp.get("decay", distribution_xp_decay_regime)
    )
    event["fusion_distribution_xp_boost_regime"] = float(
        cross_xp.get("boost", distribution_xp_boost_regime)
    )
    event["fusion_distribution_xp_adapted"] = distribution_xp
    event["fusion_xp_stability_index"] = xp_stability_index
    event["fusion_distribution_xp_variance"] = xp_variance
    event["fusion_xp_regime"] = xp_regime
    event["fusion_xp_regime_alpha_factor"] = xp_regime_alpha_factor
    event["fusion_xp_regime_decay_factor"] = xp_regime_decay_factor
    event["fusion_xp_regime_boost_factor"] = xp_regime_boost_factor
    event["fusion_score_after_distribution_xp_adapted"] = score_after_distribution
    event["fusion_score_after_xp_stability_gate"] = score_after_policy * (1.0 + distribution_xp_boost_gated)
    event["fusion_score_after_xp_regime"] = score_after_policy * (
        1.0 + float(cross_xp.get("boost", distribution_xp_boost_regime))
    )
    event["meta_policy_cross_xp_influence_raw"] = float(cross_raw)
    event["meta_policy_cross_xp_influence_gated"] = float(cross_gated)
    event["xp_alpha_after_meta_policy"] = float(cross_xp.get("alpha", distribution_xp_alpha_regime))
    event["xp_decay_after_meta_policy"] = float(cross_xp.get("decay", distribution_xp_decay_regime))
    event["xp_boost_after_meta_policy"] = float(cross_xp.get("boost", distribution_xp_boost_regime))
    score_after_meta = _safe_float(event.get("score_after_meta_policy_influence"))
    if score_after_meta is None:
        score_after_meta = float(event.get("fusion_score_after_xp_regime") or 0.0)
    event["score_after_meta_policy_cross_xp"] = float(score_after_meta) * (1.0 + float(cross_gated))
    mode_bias = compute_mode_bias(
        meta_policy_regime=str(event.get("meta_policy_regime") or ""),
        transition_phase=str(event.get("meta_policy_phase") or ""),
        stability_score=_safe_float(event.get("meta_policy_stability_index")) or 0.0,
    )
    mode_adjusted = route_mode_bias_to_step_mode(
        base_mode=str(event.get("strategy_mode") or "default"),
        mode_bias=mode_bias,
    )
    event["meta_policy_mode_bias"] = float(mode_bias)
    event["meta_policy_mode_adjusted"] = mode_adjusted
    event["mode_after_meta_policy"] = str(
        mode_adjusted.get("mode_after_meta_policy", str(event.get("strategy_mode") or "default"))
    )
    event["score_after_meta_policy_mode"] = float(event["score_after_meta_policy_cross_xp"]) * (
        1.0 + float(mode_bias)
    )
    coherence_score = compute_meta_policy_coherence_score(
        policy_vectors=[list(event.get("meta_policy_vector") or [])],
        drift_series=[_safe_float((event.get("meta_policy_drift") or {}).get("avg_drift")) or 0.0],
        stability_series=[_safe_float(event.get("meta_policy_stability_score")) or 0.0],
        transition_intensity_series=[
            _safe_float((event.get("meta_policy_transition_intensity") or {}).get("transition_rate")) or 0.0
        ],
    )
    coherence_state = classify_meta_policy_coherence_state(coherence_score)
    self_audit_state = classify_meta_policy_self_audit_state(
        coherence_score=coherence_score,
        coherence_state=coherence_state,
        meta_policy_phase=str(event.get("meta_policy_phase") or ""),
        stability_index=_safe_float(event.get("meta_policy_stability_index")) or 0.0,
        drift_avg=_safe_float((event.get("meta_policy_drift") or {}).get("avg_drift")) or 0.0,
        transition_intensity=_safe_float(
            (event.get("meta_policy_transition_intensity") or {}).get("transition_rate")
        )
        or 0.0,
    )
    coherence_influence = compute_meta_policy_coherence_influence(
        coherence_score,
        coherence_state,
        self_audit_state,
    )
    event["meta_policy_coherence_score"] = float(coherence_score)
    event["meta_policy_coherence_state"] = str(coherence_state)
    event["meta_policy_self_audit_state"] = str(self_audit_state)
    event["meta_policy_coherence_influence"] = float(coherence_influence)
    event["score_after_meta_policy_coherence"] = float(event["score_after_meta_policy_mode"]) * (
        1.0 + float(coherence_influence)
    )
    optimizer_record = {
        "meta_policy_vector": list(event.get("meta_policy_vector") or []),
        "meta_policy_stability_index": _safe_float(event.get("meta_policy_stability_index")) or 0.0,
        "meta_policy_coherence_score": float(coherence_score),
        "meta_policy_global_forecast_score": _safe_float(
            event.get("meta_policy_global_forecast_score")
        )
        or 0.0,
        "meta_policy_drift": dict(event.get("meta_policy_drift") or {}),
    }
    optimizer_params = extract_meta_policy_parameters(optimizer_record)
    optimizer_loss = compute_meta_policy_loss(optimizer_record)
    optimizer_history = load_recent_optimizer_history(
        log_root=Path(out_dir),
        max_items=16,
    )
    optimizer_stability_pre = compute_optimizer_stability_metrics(
        optimizer_history,
        grad_norm=float(optimizer_loss),
        update_norm=0.0,
        param_norm=0.0,
        mode_bias_v09=float(event.get("meta_policy_mode_bias_v0_9") or 0.0),
        score_after_v09=float(event.get("score_after_meta_policy_v0_9") or 0.0),
        base_lr=0.03,
        global_stability=_safe_float(event.get("fusion_global_stability")) or 0.0,
        alpha=0.25,
        window=16,
    )
    effective_lr_v11 = float(optimizer_stability_pre.get("effective_lr", 0.03))
    optimizer_update = compute_meta_policy_update(
        loss=optimizer_loss,
        params=optimizer_params,
        lr=effective_lr_v11,
    )
    optimizer_applied = apply_meta_policy_update(optimizer_params, optimizer_update)
    raw_param_norm = float(optimizer_applied.get("meta_policy_optimizer_param_norm", 0.0))
    hist_param_norms = [
        float(r.get("meta_policy_optimizer_param_norm") or 0.0)
        for r in optimizer_history
        if isinstance(r, Mapping)
    ]
    stable_param_target = (
        sum(hist_param_norms[-16:]) / len(hist_param_norms[-16:])
        if hist_param_norms
        else raw_param_norm
    )
    corrected_param_norm, coherence_corr_mag = apply_coherence_anchor(
        raw_param_norm,
        stable_param_target,
        str(coherence_state),
        str(self_audit_state),
        anchor_lambda=0.05,
    )
    optimizer_stability = compute_optimizer_stability_metrics(
        optimizer_history,
        grad_norm=float(optimizer_loss),
        update_norm=float(optimizer_applied.get("meta_policy_optimizer_update_norm", 0.0)),
        param_norm=float(corrected_param_norm),
        mode_bias_v09=float(event.get("meta_policy_mode_bias_v0_9") or 0.0),
        score_after_v09=float(event.get("score_after_meta_policy_v0_9") or 0.0),
        base_lr=0.03,
        global_stability=_safe_float(event.get("fusion_global_stability")) or 0.0,
        alpha=0.25,
        window=16,
    )
    event["meta_policy_optimizer_loss"] = float(optimizer_loss)
    event["meta_policy_vector_after_opt"] = list(
        optimizer_applied.get("meta_policy_vector_after_opt", [])
    )
    event["meta_policy_optimizer_update_norm"] = float(
        optimizer_applied.get("meta_policy_optimizer_update_norm", 0.0)
    )
    event["meta_policy_optimizer_param_norm"] = float(corrected_param_norm)
    event["score_after_meta_policy_optimizer"] = float(event["score_after_meta_policy_coherence"])
    event["smoothed_grad_norm"] = float(optimizer_stability.get("smoothed_grad_norm", 0.0))
    event["smoothed_update_norm"] = float(optimizer_stability.get("smoothed_update_norm", 0.0))
    event["smoothed_param_norm"] = float(optimizer_stability.get("smoothed_param_norm", 0.0))
    event["effective_lr"] = float(optimizer_stability.get("effective_lr", effective_lr_v11))
    event["coherence_correction_mag"] = float(coherence_corr_mag)
    event["optimizer_stability_state"] = str(
        optimizer_stability.get("optimizer_stability_state", "Mild-drift")
    )
    event["score_after_optimizer_v1_1"] = float(event["score_after_meta_policy_coherence"]) * (
        1.0 + min(0.02, float(coherence_corr_mag))
    )
    optimizer_coupling = optimizer_coupling_payload(
        meta_policy_phase=str(event.get("meta_policy_phase") or ""),
        fingerprint=list(event.get("meta_policy_vector") or []),
        optimizer_metrics={
            "effective_lr": float(event.get("effective_lr") or 0.0),
            "optimizer_stability_state": str(event.get("optimizer_stability_state") or ""),
        },
        stability_score=_safe_float(event.get("meta_policy_stability_index")) or 0.0,
    )
    event["optimizer_mode_v1_2"] = str(optimizer_coupling.get("optimizer_mode", "adam_like"))
    event["optimizer_direction_bias_v1_2"] = float(
        optimizer_coupling.get("optimizer_direction_bias", 0.0)
    )
    event["optimizer_coupling_effect_v1_2"] = float(
        optimizer_coupling.get("optimizer_coupling_effect", 0.0)
    )
    event["score_after_optimizer_v1_2"] = float(event["score_after_optimizer_v1_1"]) * (
        1.0 + float(event["optimizer_coupling_effect_v1_2"])
    )
    event["meta_policy_stability_feedback_v1_2"] = float(
        optimizer_coupling.get("meta_policy_stability_feedback", event.get("meta_policy_stability_index") or 0.0)
    )
    conv = convergence_payload(
        optimizer_stability_state=str(event.get("optimizer_stability_state") or ""),
        meta_policy_stability_index=float(event.get("meta_policy_stability_feedback_v1_2") or 0.0),
        meta_policy_drift=_safe_float((event.get("meta_policy_drift") or {}).get("avg_drift")) or 0.0,
        effective_lr=float(event.get("effective_lr") or 0.0),
        momentum=float(optimizer_coupling.get("optimizer_mode_beta_factor") or 1.0),
        decay=float(optimizer_coupling.get("optimizer_mode_decay_factor") or 1.0),
    )
    event["meta_policy_convergence_index"] = float(conv.get("meta_policy_convergence_index", 0.0))
    event["meta_policy_convergence_class"] = str(conv.get("meta_policy_convergence_class", "Mild"))
    event["optimizer_convergence_correction"] = float(
        conv.get("optimizer_convergence_correction", 1.0)
    )
    event["effective_lr_v1_3"] = float(conv.get("effective_lr_v1_3", 0.0))
    event["momentum_v1_3"] = float(conv.get("momentum_v1_3", 0.0))
    event["decay_v1_3"] = float(conv.get("decay_v1_3", 0.0))
    event["score_after_optimizer_v1_3"] = float(event["score_after_optimizer_v1_2"]) * float(
        event["optimizer_convergence_correction"]
    )
    evolution_xp_state = load_evolution_xp(Path(evolution_trigger_xp_path))
    evolution_trigger_xp_prev = float(evolution_xp_state.get("xp", 0.0))
    evolution_trigger_raw_v = 1.0 - float(event.get("meta_policy_convergence_index") or 0.0)
    evolution_reward_v = compute_evolution_reward(
        success=bool(event.get("success")),
        drift=float((event.get("meta_policy_drift") or {}).get("avg_drift") or 0.0),
        coherence_state=str(event.get("meta_policy_coherence_state") or ""),
        self_audit_state=str(event.get("meta_policy_self_audit_state") or ""),
        convergence_index=float(event.get("meta_policy_convergence_index") or 0.0),
    )
    evolved = compute_evolved_trigger(
        trigger_raw=evolution_trigger_raw_v,
        xp=evolution_trigger_xp_prev,
        adjustment_scale=0.02,
    )
    evolution_trigger_adjustment_v = float(evolved.get("evolution_trigger_adjustment", 0.0))
    evolution_trigger_final_v = float(evolved.get("evolution_trigger_final", evolution_trigger_raw_v))
    event["evolution_reward"] = evolution_reward_v
    event["evolution_trigger_xp"] = evolution_trigger_xp_prev
    event["evolution_trigger_raw"] = evolution_trigger_raw_v
    event["evolution_trigger_adjustment"] = evolution_trigger_adjustment_v
    event["evolution_trigger_final"] = evolution_trigger_final_v
    event["score_after_evolution_trigger_learning"] = float(event["score_after_optimizer_v1_3"]) * (
        1.0 + evolution_trigger_adjustment_v
    )
    evolution_xp_new = update_evolution_trigger_xp(
        previous_xp=evolution_trigger_xp_prev,
        reward=evolution_reward_v,
        alpha=0.2,
        decay=0.98,
    )
    save_evolution_xp(Path(evolution_trigger_xp_path), {"xp": evolution_xp_new})
    mode_bias_v09 = compute_mode_bias(
        meta_policy_regime=str(event.get("meta_policy_regime") or ""),
        transition_phase=str(event.get("meta_policy_phase") or ""),
        stability_score=_safe_float(event.get("meta_policy_stability_index")) or 0.0,
        coherence_state=coherence_state,
        self_audit_state=self_audit_state,
    )
    mode_adjusted_v09 = route_mode_bias_to_step_mode(
        base_mode=str(event.get("mode_after_meta_policy") or event.get("strategy_mode") or "default"),
        mode_bias=mode_bias_v09,
    )
    score_after_cross = _safe_float(event.get("score_after_meta_policy_cross_xp")) or 0.0
    event["meta_policy_mode_bias_coherence"] = float(
        compute_mode_bias_from_coherence(coherence_state)
    )
    event["meta_policy_mode_bias_self_audit"] = float(
        compute_mode_bias_from_self_audit(self_audit_state)
    )
    event["meta_policy_mode_bias_v0_9"] = float(mode_bias_v09)
    event["mode_after_meta_policy_v0_9"] = str(
        mode_adjusted_v09.get("mode_after_meta_policy", str(event.get("mode_after_meta_policy") or "default"))
    )
    event["score_after_meta_policy_v0_9"] = float(score_after_cross) * (1.0 + float(mode_bias_v09))

    # Lambda sequence XP learns mode/cause suitability over time.
    update_lambda_seq_xp(
        mode=str(event.get("strategy_mode") or "unknown"),
        cause=str(event.get("router_dominant_cause") or "unknown"),
        success=bool(event.get("success")),
        path=Path(lambda_xp_path),
    )
    update_beta_seq_xp(
        mode=str(event.get("strategy_mode") or "unknown"),
        cause=str(event.get("router_dominant_cause") or "unknown"),
        success=bool(event.get("success")),
        path=Path(beta_xp_path),
    )
    mode_key = str(event.get("strategy_mode") or "unknown")
    cause_key = str(event.get("router_dominant_cause") or "unknown")
    drift_after = float(event.get("metrics", {}).get("drift_after") or 0.0)
    lambda_seq_used_f = float(event.get("lambda_seq_used") or 0.15)
    failure_type = str(event.get("failure_type") or "unknown")
    is_success = bool(event.get("success"))
    has_violation = failure_type.startswith("constraint_violation")

    # Resolve/learn reward-hyper (term-level alpha/decay).
    reward_hyper = resolve_interaction_gamma_reward_hyper(
        mode=mode_key,
        cause=cause_key,
        path=Path(interaction_gamma_reward_hyper_path),
    )
    if event.get("reward_alpha_success_used") is None:
        event["reward_alpha_success_used"] = float(reward_hyper.get("alpha_success", 0.0))
    if event.get("reward_decay_success_used") is None:
        event["reward_decay_success_used"] = float(reward_hyper.get("decay_success", 0.0))
    if event.get("reward_alpha_failure_used") is None:
        event["reward_alpha_failure_used"] = float(reward_hyper.get("alpha_failure", 0.0))
    if event.get("reward_decay_failure_used") is None:
        event["reward_decay_failure_used"] = float(reward_hyper.get("decay_failure", 0.0))
    if event.get("reward_alpha_drift_used") is None:
        event["reward_alpha_drift_used"] = float(reward_hyper.get("alpha_drift", 0.0))
    if event.get("reward_decay_drift_used") is None:
        event["reward_decay_drift_used"] = float(reward_hyper.get("decay_drift", 0.0))
    if event.get("reward_alpha_violation_used") is None:
        event["reward_alpha_violation_used"] = float(reward_hyper.get("alpha_violation", 0.0))
    if event.get("reward_decay_violation_used") is None:
        event["reward_decay_violation_used"] = float(reward_hyper.get("decay_violation", 0.0))

    # Resolve reward gains (mode/cause specific).
    gain_success, gain_failure, gain_drift, gain_violation = resolve_interaction_gamma_reward_gains(
        mode=mode_key,
        cause=cause_key,
        path=Path(interaction_gamma_reward_meta_path),
    )
    if event.get("gamma_reward_success_used") is None:
        event["gamma_reward_success_used"] = gain_success
    if event.get("gamma_reward_failure_used") is None:
        event["gamma_reward_failure_used"] = gain_failure
    if event.get("gamma_reward_drift_used") is None:
        event["gamma_reward_drift_used"] = gain_drift
    if event.get("gamma_reward_violation_used") is None:
        event["gamma_reward_violation_used"] = gain_violation

    success_term = 1.0 if is_success else 0.0
    failure_term = 1.0 if not is_success else 0.0
    drift_term = max(0.0, 0.08 - drift_after) / 0.08 if drift_after < 0.08 else 0.0
    violation_term = 1.0 if has_violation else 0.0
    reward = (
        float(event["gamma_reward_success_used"]) * success_term
        + float(event["gamma_reward_failure_used"]) * failure_term
        + float(event["gamma_reward_drift_used"]) * drift_term
        + float(event["gamma_reward_violation_used"]) * violation_term
    )
    if bool(event.get("safe_fallback_used")):
        reward -= 0.3
    event["gamma_reward"] = reward

    reward_success = (1.0 if is_success else -0.3)
    reward_failure = (1.0 if not is_success else -0.3)
    reward_drift = (0.8 if drift_after < 0.05 else -0.3)
    reward_violation = (1.0 if has_violation else -0.2)
    update_interaction_gamma_reward_hyper(
        mode=mode_key,
        cause=cause_key,
        reward_terms={
            "success": reward_success,
            "failure": reward_failure,
            "drift": reward_drift,
            "violation": reward_violation,
        },
        path=Path(interaction_gamma_reward_hyper_path),
    )
    update_interaction_gamma_reward_meta(
        mode=mode_key,
        cause=cause_key,
        reward_success=reward_success,
        reward_failure=reward_failure,
        reward_drift=reward_drift,
        reward_violation=reward_violation,
        alpha_success_override=_safe_float(event.get("reward_alpha_success_used")),
        decay_success_override=_safe_float(event.get("reward_decay_success_used")),
        alpha_failure_override=_safe_float(event.get("reward_alpha_failure_used")),
        decay_failure_override=_safe_float(event.get("reward_decay_failure_used")),
        alpha_drift_override=_safe_float(event.get("reward_alpha_drift_used")),
        decay_drift_override=_safe_float(event.get("reward_decay_drift_used")),
        alpha_violation_override=_safe_float(event.get("reward_alpha_violation_used")),
        decay_violation_override=_safe_float(event.get("reward_decay_violation_used")),
        path=Path(interaction_gamma_reward_meta_path),
    )

    # Hyper-meta rewards:
    # alpha: increase adaptation when failing or drifting, decrease when stable-success.
    reward_alpha = (1.0 if not bool(event.get("success")) else -0.3) + min(1.0, drift_after)
    # decay: increase forgetting when unstable, decrease when stable-success.
    reward_decay = (0.6 if drift_after > 0.05 else -0.2) + (-0.2 if bool(event.get("success")) else 0.3)
    update_beta_seq_hyper_meta(
        mode=mode_key,
        cause=cause_key,
        reward_alpha=reward_alpha,
        reward_decay=reward_decay,
        path=Path(beta_hyper_path),
    )

    mode_alpha, mode_decay, cause_alpha, cause_decay = resolve_hyper_params(
        mode=mode_key,
        cause=cause_key,
        path=Path(beta_hyper_path),
    )

    update_beta_seq_meta(
        mode=str(event.get("strategy_mode") or "unknown"),
        cause=str(event.get("router_dominant_cause") or "unknown"),
        success=bool(event.get("success")),
        drift_after=drift_after,
        lambda_seq_used=lambda_seq_used_f,
        alpha_override=(mode_alpha + cause_alpha) / 2.0,
        decay_override=(mode_decay + cause_decay) / 2.0,
        path=Path(beta_meta_path),
    )

    record_step_sequence_event(
        event,
        state_path=Path(sequence_state_path),
        out_dir=out,
    )
    reward_alpha = (0.5 if bool(event.get("success")) else -0.5)
    if drift_after < 0.05:
        reward_alpha += 0.3
    reward_decay = -0.1 if bool(event.get("success")) else 0.2
    if failure_type.startswith("constraint_violation"):
        reward_decay += 0.5
    if drift_after > 0.1:
        reward_decay += 0.3
    update_interaction_gamma_hyper_meta(
        mode=mode_key,
        cause=cause_key,
        reward_alpha=reward_alpha,
        reward_decay=reward_decay,
        path=Path(interaction_gamma_hyper_path),
    )
    mode_alpha, mode_decay, cause_alpha, cause_decay = resolve_interaction_gamma_hyper_params(
        mode=mode_key,
        cause=cause_key,
        path=Path(interaction_gamma_hyper_path),
    )
    event["gamma_alpha_mode_used"] = mode_alpha
    event["gamma_decay_mode_used"] = mode_decay
    event["gamma_alpha_cause_used"] = cause_alpha
    event["gamma_decay_cause_used"] = cause_decay

    update_interaction_gamma_xp(
        mode=mode_key,
        cause=cause_key,
        reward=reward,
        mode_alpha_override=mode_alpha,
        mode_decay_override=mode_decay,
        cause_alpha_override=cause_alpha,
        cause_decay_override=cause_decay,
        path=Path(interaction_gamma_xp_path),
    )
    file_path = out / f"step_logic_metrics_{datetime.now(timezone.utc).strftime('%Y%m%d')}.jsonl"
    with file_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, ensure_ascii=False) + "\n")
    record_step_interaction_event(
        event,
        state_path=Path(interaction_state_path),
        out_dir=out,
    )
    return event
