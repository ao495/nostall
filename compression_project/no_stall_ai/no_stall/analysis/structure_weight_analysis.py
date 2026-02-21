"""Aggregate StructureOS logs and estimate mode-specific scoring weights."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence
from no_stall_ai.no_stall.codegen.fusion_cluster_detection import detect_fusion_clusters
from no_stall_ai.no_stall.codegen.fusion_transition_detector import detect_fusion_transitions
from no_stall_ai.no_stall.codegen.multi_pattern_stability_engine import compute_stable_patterns


EPSILON = 1e-9


def _safe_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_bool_from_status(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().lower()
    if text in {"ok", "done", "success", "passed", "true"}:
        return True
    if text in {"error", "failed", "false"}:
        return False
    return None


def iter_dict_nodes(payload: Any) -> Iterator[Mapping[str, Any]]:
    """Yield every dict node from a nested JSON-like payload."""
    if isinstance(payload, dict):
        yield payload
        for value in payload.values():
            yield from iter_dict_nodes(value)
        return
    if isinstance(payload, list):
        for item in payload:
            yield from iter_dict_nodes(item)


def _normalize_failure_cause(raw: Any) -> Dict[str, Any]:
    if not isinstance(raw, Mapping):
        return {
            "law_reject": [],
            "sigma_drop": [],
            "cost_spike": [],
            "mini_bias": {"mini_id": "", "ratio": 0.0},
            "structure_mismatch": [],
        }

    law_reject = [str(x) for x in raw.get("law_reject", []) if str(x)]
    structure_mismatch = [str(x) for x in raw.get("structure_mismatch", []) if str(x)]

    sigma_drop = []
    for item in raw.get("sigma_drop", []):
        if not isinstance(item, Mapping):
            continue
        sigma_drop.append(
            {
                "node": str(item.get("node") or ""),
                "delta": _safe_float(item.get("delta")) or 0.0,
            }
        )

    cost_spike = []
    for item in raw.get("cost_spike", []):
        if not isinstance(item, Mapping):
            continue
        before = _safe_float(item.get("cost_before")) or 0.0
        after = _safe_float(item.get("cost_after")) or 0.0
        cost_spike.append(
            {
                "node": str(item.get("node") or ""),
                "cost_before": before,
                "cost_after": after,
                "delta": (after - before),
            }
        )

    mini_bias = raw.get("mini_bias")
    if not isinstance(mini_bias, Mapping):
        mini_bias = {"mini_id": "", "ratio": 0.0}

    return {
        "law_reject": law_reject,
        "sigma_drop": sigma_drop,
        "cost_spike": cost_spike,
        "mini_bias": {
            "mini_id": str(mini_bias.get("mini_id") or ""),
            "ratio": _safe_float(mini_bias.get("ratio")) or 0.0,
        },
        "structure_mismatch": structure_mismatch,
    }


def _dominant_failure_cause(failure_cause: Mapping[str, Any]) -> str:
    law_count = len(failure_cause.get("law_reject", []))
    sigma_mag = sum(abs(_safe_float(x.get("delta")) or 0.0) for x in failure_cause.get("sigma_drop", []))
    cost_mag = sum(max(0.0, _safe_float(x.get("delta")) or 0.0) for x in failure_cause.get("cost_spike", []))
    mismatch_count = len(failure_cause.get("structure_mismatch", []))
    mini_ratio = _safe_float(failure_cause.get("mini_bias", {}).get("ratio")) or 0.0
    scored = {
        "law_reject": law_count,
        "sigma_drop": sigma_mag,
        "cost_spike": cost_mag,
        "structure_mismatch": mismatch_count,
        "mini_bias": mini_ratio,
    }
    top = max(scored.items(), key=lambda kv: kv[1])
    return top[0] if top[1] > 0 else "none"


def extract_metric_record(node: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract one structure analysis record from a dict node."""
    strategy_mode = node.get("structure_strategy_mode")
    selected = node.get("structure_selected_mode")
    selected_mode = selected.get("mode") if isinstance(selected, Mapping) else None
    if not strategy_mode and not selected_mode:
        return None

    mode = str(strategy_mode or "unknown")
    avg_sigma = _safe_float(node.get("avg_sigma"))
    if avg_sigma is None:
        avg_sigma = _safe_float(node.get("avg_sync_sigma"))
    law_score = _safe_float(node.get("law_score"))
    cost = _safe_float(node.get("cost"))
    if cost is None:
        cost = _safe_float(node.get("total_cost"))
    drift_after = _safe_float(node.get("drift_after"))
    if drift_after is None:
        drift_after = _safe_float(node.get("drift"))
    success = None
    if "success" in node:
        success = bool(node.get("success"))
    if success is None and "status" in node:
        success = _safe_bool_from_status(node.get("status"))

    failure_cause = _normalize_failure_cause(node.get("failure_cause"))
    law_reject_count = _safe_float(node.get("failure_law_reject_count"))
    if law_reject_count is None:
        law_reject_count = float(len(failure_cause.get("law_reject", [])))

    sigma_drop_avg = _safe_float(node.get("failure_sigma_drop_avg"))
    if sigma_drop_avg is None:
        deltas = [abs(_safe_float(x.get("delta")) or 0.0) for x in failure_cause.get("sigma_drop", [])]
        sigma_drop_avg = (sum(deltas) / len(deltas)) if deltas else 0.0

    cost_spike_avg = _safe_float(node.get("failure_cost_spike_avg"))
    if cost_spike_avg is None:
        deltas = [max(0.0, _safe_float(x.get("delta")) or 0.0) for x in failure_cause.get("cost_spike", [])]
        cost_spike_avg = (sum(deltas) / len(deltas)) if deltas else 0.0

    mini_bias_ratio = _safe_float(node.get("failure_mini_bias_ratio"))
    if mini_bias_ratio is None:
        mini_bias_ratio = _safe_float(failure_cause.get("mini_bias", {}).get("ratio")) or 0.0

    structure_mismatch_count = _safe_float(node.get("failure_structure_mismatch_count"))
    if structure_mismatch_count is None:
        structure_mismatch_count = float(len(failure_cause.get("structure_mismatch", [])))

    dominant_cause = str(node.get("failure_dominant_cause") or _dominant_failure_cause(failure_cause))

    if (
        avg_sigma is None
        and law_score is None
        and cost is None
        and drift_after is None
        and success is None
        and law_reject_count == 0
        and sigma_drop_avg == 0
        and cost_spike_avg == 0
        and mini_bias_ratio == 0
        and structure_mismatch_count == 0
    ):
        return None

    return {
        "mode": mode,
        "selected_mode": str(selected_mode or ""),
        "avg_sigma": avg_sigma,
        "law_score": law_score,
        "cost": cost,
        "drift_after": drift_after,
        "success": success,
        "failure_cause": failure_cause,
        "failure_law_reject_count": law_reject_count,
        "failure_sigma_drop_avg": sigma_drop_avg,
        "failure_cost_spike_avg": cost_spike_avg,
        "failure_mini_bias_ratio": mini_bias_ratio,
        "failure_structure_mismatch_count": structure_mismatch_count,
        "failure_dominant_cause": dominant_cause,
    }


def extract_step_learning_record(node: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    mode = node.get("strategy_mode")
    failure_type = node.get("failure_type")
    if mode is None and failure_type is None:
        return None
    if "output_schema_ok" not in node and "safe_fallback_used" not in node:
        return None

    success_raw = node.get("success")
    success = bool(success_raw) if success_raw is not None else None
    output_schema_ok = node.get("output_schema_ok")
    output_schema_ok_bool = bool(output_schema_ok) if output_schema_ok is not None else None
    safe_fallback = node.get("safe_fallback_used")
    safe_fallback_bool = bool(safe_fallback) if safe_fallback is not None else None
    metrics = node.get("metrics") if isinstance(node.get("metrics"), Mapping) else {}

    return {
        "mode": str(mode or "unknown"),
        "timestamp": str(node.get("timestamp") or ""),
        "success": success,
        "output_schema_ok": output_schema_ok_bool,
        "safe_fallback_used": safe_fallback_bool,
        "failure_type": str(failure_type or "none"),
        "router_dominant_cause": str(node.get("router_dominant_cause") or ""),
        "router_mode": str(node.get("router_mode") or ""),
        "router_confidence": _safe_float(node.get("router_confidence")),
        "patch_strategy": str(node.get("patch_strategy") or "none"),
        "patch_applied": bool(node.get("patch_applied", False)),
        "lambda_seq_used": _safe_float(node.get("lambda_seq_used")),
        "beta_mode_used": _safe_float(node.get("beta_mode_used")),
        "beta_cause_used": _safe_float(node.get("beta_cause_used")),
        "base_beta_mode_used": _safe_float(node.get("base_beta_mode_used")),
        "base_beta_cause_used": _safe_float(node.get("base_beta_cause_used")),
        "beta_gain_mode_used": _safe_float(node.get("beta_gain_mode_used")),
        "beta_gain_cause_used": _safe_float(node.get("beta_gain_cause_used")),
        "alpha_mode_used": _safe_float(node.get("alpha_mode_used")),
        "decay_mode_used": _safe_float(node.get("decay_mode_used")),
        "alpha_cause_used": _safe_float(node.get("alpha_cause_used")),
        "decay_cause_used": _safe_float(node.get("decay_cause_used")),
        "gamma_mode_used": _safe_float(node.get("gamma_mode_used")),
        "gamma_cause_used": _safe_float(node.get("gamma_cause_used")),
        "gamma_final_used": _safe_float(node.get("gamma_final_used")),
        "gamma_reward": _safe_float(node.get("gamma_reward")),
        "gamma_alpha_mode_used": _safe_float(node.get("gamma_alpha_mode_used")),
        "gamma_decay_mode_used": _safe_float(node.get("gamma_decay_mode_used")),
        "gamma_alpha_cause_used": _safe_float(node.get("gamma_alpha_cause_used")),
        "gamma_decay_cause_used": _safe_float(node.get("gamma_decay_cause_used")),
        "gamma_reward_success_used": _safe_float(node.get("gamma_reward_success_used")),
        "gamma_reward_failure_used": _safe_float(node.get("gamma_reward_failure_used")),
        "gamma_reward_drift_used": _safe_float(node.get("gamma_reward_drift_used")),
        "gamma_reward_violation_used": _safe_float(node.get("gamma_reward_violation_used")),
        "reward_alpha_success_used": _safe_float(node.get("reward_alpha_success_used")),
        "reward_decay_success_used": _safe_float(node.get("reward_decay_success_used")),
        "reward_alpha_failure_used": _safe_float(node.get("reward_alpha_failure_used")),
        "reward_decay_failure_used": _safe_float(node.get("reward_decay_failure_used")),
        "reward_alpha_drift_used": _safe_float(node.get("reward_alpha_drift_used")),
        "reward_decay_drift_used": _safe_float(node.get("reward_decay_drift_used")),
        "reward_alpha_violation_used": _safe_float(node.get("reward_alpha_violation_used")),
        "reward_decay_violation_used": _safe_float(node.get("reward_decay_violation_used")),
        "fusion_mode_used": str(node.get("fusion_mode_used") or ""),
        "fusion_cause_used": str(node.get("fusion_cause_used") or ""),
        "fusion_terms_used": str(node.get("fusion_terms_used") or ""),
        "fusion_prior_used": _safe_float(node.get("fusion_prior_used")),
        "fusion_transition_prior_used": _safe_float(node.get("fusion_transition_prior_used")),
        "fusion_stability_index": _safe_float(node.get("fusion_stability_index")),
        "fusion_stable_pattern_prior_used": _safe_float(node.get("fusion_stable_pattern_prior_used")),
        "fusion_stable_pattern_top_id": str(node.get("fusion_stable_pattern_top_id") or ""),
        "fusion_stable_pattern_temporal_weight": _safe_float(
            node.get("fusion_stable_pattern_temporal_weight")
        ),
        "fusion_stable_pattern_final_prior": _safe_float(node.get("fusion_stable_pattern_final_prior")),
        "fusion_stable_pattern_drift": _safe_float(node.get("fusion_stable_pattern_drift")),
        "fusion_stable_pattern_forecast": _safe_float(node.get("fusion_stable_pattern_forecast")),
        "fusion_stable_pattern_forecast_prior_raw": _safe_float(
            node.get("fusion_stable_pattern_forecast_prior_raw")
        ),
        "fusion_forecast_stability_index": _safe_float(node.get("fusion_forecast_stability_index")),
        "fusion_stable_pattern_forecast_prior_used": _safe_float(
            node.get("fusion_stable_pattern_forecast_prior_used")
        ),
        "fusion_global_stability": _safe_float(node.get("fusion_global_stability")),
        "fusion_global_stability_class": str(node.get("fusion_global_stability_class") or ""),
        "fusion_propagation_bias": _safe_float(node.get("fusion_propagation_bias")),
        "fusion_score_after_propagation": _safe_float(node.get("fusion_score_after_propagation")),
        "fusion_mini_policy_bias": _safe_float(node.get("fusion_mini_policy_bias")),
        "fusion_step_policy_bias": _safe_float(node.get("fusion_step_policy_bias")),
        "fusion_mode_bias": _safe_float(node.get("fusion_mode_bias")),
        "fusion_score_after_policy_distribution": _safe_float(
            node.get("fusion_score_after_policy_distribution")
        ),
        "fusion_propagation_temporal_weight": _safe_float(
            node.get("fusion_propagation_temporal_weight")
        ),
        "fusion_mini_policy_bias_final": _safe_float(node.get("fusion_mini_policy_bias_final")),
        "fusion_step_policy_bias_final": _safe_float(node.get("fusion_step_policy_bias_final")),
        "fusion_mode_policy_bias_final": _safe_float(node.get("fusion_mode_policy_bias_final")),
        "fusion_distribution_reward": _safe_float(node.get("fusion_distribution_reward")),
        "fusion_distribution_xp": _safe_float(node.get("fusion_distribution_xp")),
        "fusion_distribution_xp_boost": _safe_float(node.get("fusion_distribution_xp_boost")),
        "fusion_score_after_distribution_xp": _safe_float(
            node.get("fusion_score_after_distribution_xp")
        ),
        "fusion_distribution_xp_alpha": _safe_float(node.get("fusion_distribution_xp_alpha")),
        "fusion_distribution_xp_decay": _safe_float(node.get("fusion_distribution_xp_decay")),
        "fusion_distribution_xp_alpha_gated": _safe_float(node.get("fusion_distribution_xp_alpha_gated")),
        "fusion_distribution_xp_decay_gated": _safe_float(node.get("fusion_distribution_xp_decay_gated")),
        "fusion_distribution_xp_boost_gated": _safe_float(node.get("fusion_distribution_xp_boost_gated")),
        "fusion_distribution_xp_alpha_regime": _safe_float(node.get("fusion_distribution_xp_alpha_regime")),
        "fusion_distribution_xp_decay_regime": _safe_float(node.get("fusion_distribution_xp_decay_regime")),
        "fusion_distribution_xp_boost_regime": _safe_float(node.get("fusion_distribution_xp_boost_regime")),
        "fusion_distribution_xp_adapted": _safe_float(node.get("fusion_distribution_xp_adapted")),
        "fusion_xp_stability_index": _safe_float(node.get("fusion_xp_stability_index")),
        "fusion_distribution_xp_variance": _safe_float(node.get("fusion_distribution_xp_variance")),
        "fusion_xp_regime": str(node.get("fusion_xp_regime") or ""),
        "fusion_xp_regime_alpha_factor": _safe_float(node.get("fusion_xp_regime_alpha_factor")),
        "fusion_xp_regime_decay_factor": _safe_float(node.get("fusion_xp_regime_decay_factor")),
        "fusion_xp_regime_boost_factor": _safe_float(node.get("fusion_xp_regime_boost_factor")),
        "fusion_score_after_distribution_xp_adapted": _safe_float(
            node.get("fusion_score_after_distribution_xp_adapted")
        ),
        "fusion_score_after_xp_stability_gate": _safe_float(
            node.get("fusion_score_after_xp_stability_gate")
        ),
        "fusion_score_after_xp_regime": _safe_float(node.get("fusion_score_after_xp_regime")),
        "meta_policy_fingerprint": (
            dict(node.get("meta_policy_fingerprint"))
            if isinstance(node.get("meta_policy_fingerprint"), Mapping)
            else {}
        ),
        "meta_policy_vector": (
            [float(v) for v in node.get("meta_policy_vector", []) if _safe_float(v) is not None]
            if isinstance(node.get("meta_policy_vector"), list)
            else []
        ),
        "meta_policy_regime_tag": str(node.get("meta_policy_regime_tag") or ""),
        "meta_policy_drift": (
            dict(node.get("meta_policy_drift"))
            if isinstance(node.get("meta_policy_drift"), Mapping)
            else {}
        ),
        "meta_policy_regime": str(node.get("meta_policy_regime") or ""),
        "meta_policy_stability_score": _safe_float(node.get("meta_policy_stability_score")),
        "meta_policy_transitions": (
            dict(node.get("meta_policy_transitions"))
            if isinstance(node.get("meta_policy_transitions"), Mapping)
            else {"transition_points": []}
        ),
        "meta_policy_phase": str(node.get("meta_policy_phase") or ""),
        "meta_policy_transition_intensity": (
            dict(node.get("meta_policy_transition_intensity"))
            if isinstance(node.get("meta_policy_transition_intensity"), Mapping)
            else {"transition_rate": 0.0, "avg_transition_strength": 0.0, "phase_histogram": {}}
        ),
        "meta_policy_stability_index": _safe_float(node.get("meta_policy_stability_index")),
        "meta_policy_forecast_next_transition_prob": _safe_float(
            node.get("meta_policy_forecast_next_transition_prob")
        ),
        "meta_policy_forecast_type": str(node.get("meta_policy_forecast_type") or ""),
        "meta_policy_forecast_horizon": _safe_float(node.get("meta_policy_forecast_horizon")),
        "meta_policy_global_forecast_score": _safe_float(
            node.get("meta_policy_global_forecast_score")
        ),
        "meta_policy_influence_raw": _safe_float(node.get("meta_policy_influence_raw")),
        "meta_policy_influence_scale": _safe_float(node.get("meta_policy_influence_scale")),
        "meta_policy_influence_distribution": (
            dict(node.get("meta_policy_influence_distribution"))
            if isinstance(node.get("meta_policy_influence_distribution"), Mapping)
            else {"mini_policy_bias": 0.0, "step_policy_bias": 0.0, "mode_bias": 0.0}
        ),
        "meta_policy_influence_score": _safe_float(node.get("meta_policy_influence_score")),
        "score_after_meta_policy_influence": _safe_float(
            node.get("score_after_meta_policy_influence")
        ),
        "meta_policy_cross_xp_influence_raw": _safe_float(
            node.get("meta_policy_cross_xp_influence_raw")
        ),
        "meta_policy_cross_xp_influence_gated": _safe_float(
            node.get("meta_policy_cross_xp_influence_gated")
        ),
        "xp_alpha_after_meta_policy": _safe_float(node.get("xp_alpha_after_meta_policy")),
        "xp_decay_after_meta_policy": _safe_float(node.get("xp_decay_after_meta_policy")),
        "xp_boost_after_meta_policy": _safe_float(node.get("xp_boost_after_meta_policy")),
        "score_after_meta_policy_cross_xp": _safe_float(
            node.get("score_after_meta_policy_cross_xp")
        ),
        "meta_policy_mode_bias": _safe_float(node.get("meta_policy_mode_bias")),
        "meta_policy_mode_adjusted": (
            dict(node.get("meta_policy_mode_adjusted"))
            if isinstance(node.get("meta_policy_mode_adjusted"), Mapping)
            else {"mode_after_meta_policy": str(node.get("mode_after_meta_policy") or "")}
        ),
        "mode_after_meta_policy": str(node.get("mode_after_meta_policy") or ""),
        "score_after_meta_policy_mode": _safe_float(node.get("score_after_meta_policy_mode")),
        "meta_policy_mode_bias_coherence": _safe_float(node.get("meta_policy_mode_bias_coherence")),
        "meta_policy_mode_bias_self_audit": _safe_float(node.get("meta_policy_mode_bias_self_audit")),
        "meta_policy_mode_bias_v0_9": _safe_float(node.get("meta_policy_mode_bias_v0_9")),
        "mode_after_meta_policy_v0_9": str(node.get("mode_after_meta_policy_v0_9") or ""),
        "score_after_meta_policy_v0_9": _safe_float(node.get("score_after_meta_policy_v0_9")),
        "meta_policy_coherence_score": _safe_float(node.get("meta_policy_coherence_score")),
        "meta_policy_coherence_state": str(node.get("meta_policy_coherence_state") or ""),
        "meta_policy_self_audit_state": str(node.get("meta_policy_self_audit_state") or ""),
        "meta_policy_coherence_influence": _safe_float(node.get("meta_policy_coherence_influence")),
        "score_after_meta_policy_coherence": _safe_float(
            node.get("score_after_meta_policy_coherence")
        ),
        "meta_policy_optimizer_loss": _safe_float(node.get("meta_policy_optimizer_loss")),
        "meta_policy_vector_after_opt": (
            [float(v) for v in node.get("meta_policy_vector_after_opt", []) if _safe_float(v) is not None]
            if isinstance(node.get("meta_policy_vector_after_opt"), list)
            else []
        ),
        "meta_policy_optimizer_update_norm": _safe_float(
            node.get("meta_policy_optimizer_update_norm")
        ),
        "meta_policy_optimizer_param_norm": _safe_float(
            node.get("meta_policy_optimizer_param_norm")
        ),
        "score_after_meta_policy_optimizer": _safe_float(
            node.get("score_after_meta_policy_optimizer")
        ),
        "smoothed_grad_norm": _safe_float(node.get("smoothed_grad_norm")),
        "smoothed_update_norm": _safe_float(node.get("smoothed_update_norm")),
        "smoothed_param_norm": _safe_float(node.get("smoothed_param_norm")),
        "effective_lr": _safe_float(node.get("effective_lr")),
        "coherence_correction_mag": _safe_float(node.get("coherence_correction_mag")),
        "optimizer_stability_state": str(node.get("optimizer_stability_state") or ""),
        "score_after_optimizer_v1_1": _safe_float(node.get("score_after_optimizer_v1_1")),
        "optimizer_mode_v1_2": str(node.get("optimizer_mode_v1_2") or ""),
        "optimizer_direction_bias_v1_2": _safe_float(node.get("optimizer_direction_bias_v1_2")),
        "optimizer_coupling_effect_v1_2": _safe_float(node.get("optimizer_coupling_effect_v1_2")),
        "score_after_optimizer_v1_2": _safe_float(node.get("score_after_optimizer_v1_2")),
        "meta_policy_stability_feedback_v1_2": _safe_float(
            node.get("meta_policy_stability_feedback_v1_2")
        ),
        "meta_policy_convergence_index": _safe_float(node.get("meta_policy_convergence_index")),
        "meta_policy_convergence_class": str(node.get("meta_policy_convergence_class") or ""),
        "optimizer_convergence_correction": _safe_float(
            node.get("optimizer_convergence_correction")
        ),
        "effective_lr_v1_3": _safe_float(node.get("effective_lr_v1_3")),
        "momentum_v1_3": _safe_float(node.get("momentum_v1_3")),
        "decay_v1_3": _safe_float(node.get("decay_v1_3")),
        "score_after_optimizer_v1_3": _safe_float(node.get("score_after_optimizer_v1_3")),
        "evolution_reward": _safe_float(node.get("evolution_reward")),
        "evolution_trigger_xp": _safe_float(node.get("evolution_trigger_xp")),
        "evolution_trigger_raw": _safe_float(node.get("evolution_trigger_raw")),
        "evolution_trigger_adjustment": _safe_float(node.get("evolution_trigger_adjustment")),
        "evolution_trigger_final": _safe_float(node.get("evolution_trigger_final")),
        "score_after_evolution_trigger_learning": _safe_float(
            node.get("score_after_evolution_trigger_learning")
        ),
        "sigma_after": _safe_float(metrics.get("sigma_after")),
        "law_score": _safe_float(metrics.get("law_score")),
        "cost": _safe_float(metrics.get("cost")),
        "drift_after": _safe_float(metrics.get("drift_after")),
    }


def load_records_from_path(path: Path) -> List[Dict[str, Any]]:
    """Load and extract metric records from one JSON or JSONL file."""
    if not path.exists():
        return []

    records: List[Dict[str, Any]] = []
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as f:
            for line in f:
                text = line.strip()
                if not text:
                    continue
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    continue
                for node in iter_dict_nodes(payload):
                    rec = extract_metric_record(node)
                    if rec:
                        records.append(rec)
        return records

    if suffix == ".json":
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        for node in iter_dict_nodes(payload):
            rec = extract_metric_record(node)
            if rec:
                records.append(rec)
    return records


def collect_step_learning_records(paths: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        if not path.exists():
            continue
        suffix = path.suffix.lower()
        if suffix not in {".json", ".jsonl"}:
            continue
        if suffix == ".jsonl":
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    text = line.strip()
                    if not text:
                        continue
                    try:
                        payload = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    for node in iter_dict_nodes(payload):
                        rec = extract_step_learning_record(node)
                        if rec:
                            rows.append(rec)
        else:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for node in iter_dict_nodes(payload):
                rec = extract_step_learning_record(node)
                if rec:
                    rows.append(rec)
    return rows


def collect_step_sequence_records(paths: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        if not path.exists():
            continue
        if "step_sequence_patterns_" not in path.name:
            continue
        suffix = path.suffix.lower()
        if suffix not in {".json", ".jsonl"}:
            continue
        if suffix == ".jsonl":
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    text = line.strip()
                    if not text:
                        continue
                    try:
                        payload = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(payload, Mapping):
                        rows.append(dict(payload))
        else:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(payload, list):
                rows.extend([dict(x) for x in payload if isinstance(x, Mapping)])
            elif isinstance(payload, Mapping):
                rows.append(dict(payload))
    return rows


def collect_step_interaction_records(paths: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        if not path.exists():
            continue
        if "step_interaction_edges_" not in path.name:
            continue
        suffix = path.suffix.lower()
        if suffix not in {".json", ".jsonl"}:
            continue
        if suffix == ".jsonl":
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    text = line.strip()
                    if not text:
                        continue
                    try:
                        payload = json.loads(text)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(payload, Mapping):
                        rows.append(dict(payload))
        else:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(payload, list):
                rows.extend([dict(x) for x in payload if isinstance(x, Mapping)])
            elif isinstance(payload, Mapping):
                rows.append(dict(payload))
    return rows


def pearson_corr(xs: Sequence[float], ys: Sequence[float]) -> Optional[float]:
    """Compute Pearson correlation; return None when undefined."""
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    dx = [x - mx for x in xs]
    dy = [y - my for y in ys]
    num = sum(a * b for a, b in zip(dx, dy))
    den_x = math.sqrt(sum(a * a for a in dx))
    den_y = math.sqrt(sum(b * b for b in dy))
    if den_x <= EPSILON or den_y <= EPSILON:
        return None
    return num / (den_x * den_y)


def _mean(values: Iterable[Optional[float]]) -> Optional[float]:
    nums = [v for v in values if v is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def _success_rate(values: Iterable[Optional[bool]]) -> Optional[float]:
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return sum(1.0 if v else 0.0 for v in vals) / len(vals)


def _corr_with_failure(rows: Sequence[Mapping[str, Any]], key: str) -> Optional[float]:
    pairs = []
    for r in rows:
        success = r.get("success")
        metric = _safe_float(r.get(key))
        if success is None or metric is None:
            continue
        pairs.append((1.0 if (not bool(success)) else 0.0, metric))
    return pearson_corr([x for x, _ in pairs], [y for _, y in pairs])


def summarize_by_mode(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Build per-strategy summary and correlations."""
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        grouped[str(rec.get("mode") or "unknown")].append(rec)

    summary: Dict[str, Dict[str, Any]] = {}
    for mode, rows in grouped.items():
        avg_sigma = _mean(r.get("avg_sigma") for r in rows)
        avg_law = _mean(r.get("law_score") for r in rows)
        avg_cost = _mean(r.get("cost") for r in rows)
        avg_drift = _mean(r.get("drift_after") for r in rows)
        success_rate = _success_rate(r.get("success") for r in rows)

        sigma_drift_ratio = None
        if avg_sigma is not None and avg_drift is not None:
            sigma_drift_ratio = avg_sigma / (avg_drift + EPSILON)
        law_efficiency = None
        if avg_law is not None and avg_cost is not None and abs(avg_cost) > EPSILON:
            law_efficiency = avg_law / avg_cost
        structure_robustness = None
        if success_rate is not None and avg_drift is not None:
            structure_robustness = success_rate * (1.0 - avg_drift)

        success_sigma_pairs = [
            (1.0 if r["success"] else 0.0, r["avg_sigma"])
            for r in rows
            if r.get("success") is not None and r.get("avg_sigma") is not None
        ]
        success_law_pairs = [
            (1.0 if r["success"] else 0.0, r["law_score"])
            for r in rows
            if r.get("success") is not None and r.get("law_score") is not None
        ]
        success_cost_pairs = [
            (1.0 if r["success"] else 0.0, r["cost"])
            for r in rows
            if r.get("success") is not None and r.get("cost") is not None
        ]
        law_sigma_pairs = [
            (r["law_score"], r["avg_sigma"])
            for r in rows
            if r.get("law_score") is not None and r.get("avg_sigma") is not None
        ]
        drift_sigma_pairs = [
            (r["drift_after"], r["avg_sigma"])
            for r in rows
            if r.get("drift_after") is not None and r.get("avg_sigma") is not None
        ]

        failure_dominant_counts: Dict[str, int] = defaultdict(int)
        for row in rows:
            cause = str(row.get("failure_dominant_cause") or "none")
            failure_dominant_counts[cause] += 1

        fail_rate = (1.0 - success_rate) if success_rate is not None else None
        avg_failure_law_reject_count = _mean(_safe_float(r.get("failure_law_reject_count")) for r in rows)
        avg_failure_sigma_drop = _mean(_safe_float(r.get("failure_sigma_drop_avg")) for r in rows)
        avg_failure_cost_spike = _mean(_safe_float(r.get("failure_cost_spike_avg")) for r in rows)
        avg_failure_mini_bias = _mean(_safe_float(r.get("failure_mini_bias_ratio")) for r in rows)
        avg_failure_structure_mismatch = _mean(
            _safe_float(r.get("failure_structure_mismatch_count")) for r in rows
        )

        summary[mode] = {
            "samples": len(rows),
            "success_rate": success_rate,
            "fail_rate": fail_rate,
            "avg_sigma": avg_sigma,
            "avg_law_score": avg_law,
            "avg_cost": avg_cost,
            "avg_drift_after": avg_drift,
            "sigma_drift_ratio": sigma_drift_ratio,
            "law_efficiency": law_efficiency,
            "structure_robustness": structure_robustness,
            "failure_metrics": {
                "avg_law_reject_count": avg_failure_law_reject_count,
                "avg_sigma_drop": avg_failure_sigma_drop,
                "avg_cost_spike": avg_failure_cost_spike,
                "avg_mini_bias_ratio": avg_failure_mini_bias,
                "avg_structure_mismatch_count": avg_failure_structure_mismatch,
                "dominant_failure_cause": max(
                    failure_dominant_counts.items(),
                    key=lambda kv: kv[1],
                )[0]
                if failure_dominant_counts
                else "none",
                "dominant_failure_cause_counts": dict(failure_dominant_counts),
            },
            "correlations": {
                "success_vs_avg_sigma": pearson_corr(
                    [x for x, _ in success_sigma_pairs],
                    [y for _, y in success_sigma_pairs],
                ),
                "success_vs_law_score": pearson_corr(
                    [x for x, _ in success_law_pairs],
                    [y for _, y in success_law_pairs],
                ),
                "success_vs_cost": pearson_corr(
                    [x for x, _ in success_cost_pairs],
                    [y for _, y in success_cost_pairs],
                ),
                "law_score_vs_avg_sigma": pearson_corr(
                    [x for x, _ in law_sigma_pairs],
                    [y for _, y in law_sigma_pairs],
                ),
                "drift_after_vs_avg_sigma": pearson_corr(
                    [x for x, _ in drift_sigma_pairs],
                    [y for _, y in drift_sigma_pairs],
                ),
                "fail_rate_vs_law_reject_count": _corr_with_failure(rows, "failure_law_reject_count"),
                "fail_rate_vs_sigma_drop_avg": _corr_with_failure(rows, "failure_sigma_drop_avg"),
                "fail_rate_vs_cost_spike_avg": _corr_with_failure(rows, "failure_cost_spike_avg"),
                "fail_rate_vs_mini_bias_ratio": _corr_with_failure(rows, "failure_mini_bias_ratio"),
                "fail_rate_vs_structure_mismatch_count": _corr_with_failure(
                    rows,
                    "failure_structure_mismatch_count",
                ),
            },
        }
    return summary


def summarize_step_learning_by_mode(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        grouped[str(rec.get("mode") or "unknown")].append(rec)

    out: Dict[str, Dict[str, Any]] = {}
    for mode, rows in grouped.items():
        success_rate = _success_rate(r.get("success") for r in rows)
        schema_match_rate = _success_rate(r.get("output_schema_ok") for r in rows)
        fallback_rate = _mean((1.0 if bool(r.get("safe_fallback_used")) else 0.0) for r in rows)
        violation_rate = _mean(
            (1.0 if str(r.get("failure_type") or "").startswith("constraint_violation") else 0.0)
            for r in rows
        )
        pairs = [
            (1.0 if bool(r.get("success")) else 0.0, _safe_float(r.get("sigma_after")))
            for r in rows
            if r.get("success") is not None and _safe_float(r.get("sigma_after")) is not None
        ]
        out[mode] = {
            "samples": len(rows),
            "step_logic_success_rate": success_rate,
            "step_output_schema_match_rate": schema_match_rate,
            "step_constraint_violation_rate": violation_rate,
            "step_safe_fallback_usage_rate": fallback_rate,
            "step_success_vs_sigma_corr": pearson_corr(
                [x for x, _ in pairs],
                [y for _, y in pairs],
            ),
            "lambda_seq_avg": _mean(_safe_float(r.get("lambda_seq_used")) for r in rows),
            "lambda_seq_success_corr": pearson_corr(
                [1.0 if bool(r.get("success")) else 0.0 for r in rows if r.get("success") is not None and _safe_float(r.get("lambda_seq_used")) is not None],
                [float(_safe_float(r.get("lambda_seq_used"))) for r in rows if r.get("success") is not None and _safe_float(r.get("lambda_seq_used")) is not None],
            ),
        }
    return out


def summarize_step_router_correlation(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    causes = sorted(
        {
            str(r.get("router_dominant_cause") or "")
            for r in records
            if str(r.get("router_dominant_cause") or "")
        }
    )
    modes = sorted({str(r.get("mode") or "unknown") for r in records})
    failure_types = sorted({str(r.get("failure_type") or "none") for r in records})

    cause_rows = []
    for cause in causes:
        rows = [r for r in records if str(r.get("router_dominant_cause") or "") == cause]
        cause_rows.append(
            {
                "cause": cause,
                "samples": len(rows),
                "step_success_rate": _success_rate(r.get("success") for r in rows),
                "schema_match_rate": _success_rate(r.get("output_schema_ok") for r in rows),
                "fallback_usage_rate": _mean(
                    (1.0 if bool(r.get("safe_fallback_used")) else 0.0)
                    for r in rows
                    if r.get("safe_fallback_used") is not None
                ),
            }
        )

    mode_quality = []
    for mode in modes:
        rows = [r for r in records if str(r.get("mode") or "unknown") == mode]
        mode_quality.append(
            {
                "mode": mode,
                "samples": len(rows),
                "step_success_rate": _success_rate(r.get("success") for r in rows),
                "schema_match_rate": _success_rate(r.get("output_schema_ok") for r in rows),
                "fallback_usage_rate": _mean(
                    (1.0 if bool(r.get("safe_fallback_used")) else 0.0)
                    for r in rows
                    if r.get("safe_fallback_used") is not None
                ),
            }
        )

    # failure_type x mode x success_rate matrix
    failure_mode_success: Dict[str, Dict[str, Optional[float]]] = {}
    for ft in failure_types:
        failure_mode_success[ft] = {}
        for mode in modes:
            rows = [
                r
                for r in records
                if str(r.get("failure_type") or "none") == ft and str(r.get("mode") or "unknown") == mode
            ]
            failure_mode_success[ft][mode] = _success_rate(r.get("success") for r in rows)

    # patch effect x cause (fallback used as patch proxy)
    patch_effect_by_cause = []
    for cause in causes:
        rows = [r for r in records if str(r.get("router_dominant_cause") or "") == cause]
        with_fallback = [r for r in rows if bool(r.get("safe_fallback_used"))]
        without_fallback = [r for r in rows if not bool(r.get("safe_fallback_used"))]
        patch_effect_by_cause.append(
            {
                "cause": cause,
                "fallback_success_rate": _success_rate(r.get("success") for r in with_fallback),
                "non_fallback_success_rate": _success_rate(r.get("success") for r in without_fallback),
                "fallback_rate": _mean(
                    (1.0 if bool(r.get("safe_fallback_used")) else 0.0)
                    for r in rows
                    if r.get("safe_fallback_used") is not None
                ),
            }
        )

    def _corr(metric_key: str, fn):
        pairs = [
            (1.0 if bool(r.get("success")) else 0.0, fn(r))
            for r in records
            if r.get("success") is not None and fn(r) is not None
        ]
        if len(pairs) < 2:
            return None
        return pearson_corr([x for x, _ in pairs], [y for _, y in pairs])

    cross = {
        "step_success_vs_sigma_after": _corr("sigma_after", lambda r: _safe_float(r.get("sigma_after"))),
        "schema_match_vs_law_score": pearson_corr(
            [1.0 if bool(r.get("output_schema_ok")) else 0.0 for r in records if r.get("output_schema_ok") is not None and _safe_float(r.get("law_score")) is not None],
            [float(_safe_float(r.get("law_score"))) for r in records if r.get("output_schema_ok") is not None and _safe_float(r.get("law_score")) is not None],
        )
        if any(r.get("output_schema_ok") is not None and _safe_float(r.get("law_score")) is not None for r in records)
        else None,
        "fallback_usage_vs_cost": pearson_corr(
            [1.0 if bool(r.get("safe_fallback_used")) else 0.0 for r in records if r.get("safe_fallback_used") is not None and _safe_float(r.get("cost")) is not None],
            [float(_safe_float(r.get("cost"))) for r in records if r.get("safe_fallback_used") is not None and _safe_float(r.get("cost")) is not None],
        )
        if any(r.get("safe_fallback_used") is not None and _safe_float(r.get("cost")) is not None for r in records)
        else None,
        "failure_count_vs_final_success": _corr("failure", lambda r: 1.0 if str(r.get("failure_type") or "none") != "none" else 0.0),
    }

    return {
        "cause_step_metrics": cause_rows,
        "mode_step_quality": mode_quality,
        "failure_type_mode_success": failure_mode_success,
        "patch_effect_by_cause": patch_effect_by_cause,
        "cross_correlations": cross,
    }


def summarize_patch_strategy_correlation(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Dict[str, float]]]:
    table: Dict[str, Dict[str, Dict[str, float]]] = {}
    for r in records:
        cause = str(r.get("router_dominant_cause") or "unknown")
        strategy = str(r.get("patch_strategy") or "none")
        success = 1.0 if bool(r.get("success")) else 0.0

        table.setdefault(cause, {})
        table[cause].setdefault(strategy, {"success": 0.0, "count": 0.0, "success_rate": 0.0})
        table[cause][strategy]["success"] += success
        table[cause][strategy]["count"] += 1.0

    for cause, strat_data in table.items():
        for strategy, v in strat_data.items():
            count = float(v.get("count", 0.0))
            success = float(v.get("success", 0.0))
            v["success_rate"] = success / max(1.0, count)
    return table


def summarize_patch_strategy_xp(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, float]]:
    out: Dict[str, Dict[str, float]] = {}
    for r in records:
        strategy = str(r.get("patch_strategy") or "none")
        row = out.setdefault(
            strategy,
            {"success": 0.0, "fail": 0.0, "trials": 0.0, "success_rate": 0.0},
        )
        ok = bool(r.get("success"))
        if ok:
            row["success"] += 1.0
        else:
            row["fail"] += 1.0
        row["trials"] += 1.0
    for _, row in out.items():
        trials = float(row.get("trials", 0.0))
        success = float(row.get("success", 0.0))
        row["success_rate"] = (success / trials) if trials > 0 else 0.0
    return out


def summarize_lambda_seq(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    values = [float(_safe_float(r.get("lambda_seq_used"))) for r in records if _safe_float(r.get("lambda_seq_used")) is not None]
    by_mode: Dict[str, List[float]] = defaultdict(list)
    by_cause: Dict[str, List[float]] = defaultdict(list)
    by_bucket: Dict[str, List[float]] = defaultdict(list)
    for r in records:
        value = _safe_float(r.get("lambda_seq_used"))
        if value is None:
            continue
        by_mode[str(r.get("mode") or "unknown")].append(float(value))
        by_cause[str(r.get("router_dominant_cause") or "unknown")].append(float(value))
        ts = str(r.get("timestamp") or "")
        if ts:
            by_bucket[ts[:10]].append(float(value))

    success_pairs = [
        (1.0 if bool(r.get("success")) else 0.0, float(_safe_float(r.get("lambda_seq_used"))))
        for r in records
        if r.get("success") is not None and _safe_float(r.get("lambda_seq_used")) is not None
    ]
    return {
        "count": len(values),
        "avg": (sum(values) / len(values)) if values else None,
        "min": min(values) if values else None,
        "max": max(values) if values else None,
        "success_corr": pearson_corr([x for x, _ in success_pairs], [y for _, y in success_pairs]) if len(success_pairs) >= 2 else None,
        "by_mode_avg": {k: (sum(v) / len(v)) if v else None for k, v in by_mode.items()},
        "by_cause_avg": {k: (sum(v) / len(v)) if v else None for k, v in by_cause.items()},
        "timeline": [{"bucket": k, "lambda_avg": (sum(v) / len(v)) if v else None} for k, v in sorted(by_bucket.items())],
    }


def summarize_beta_seq(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode: Dict[str, List[float]] = defaultdict(list)
    by_cause: Dict[str, List[float]] = defaultdict(list)
    by_bucket: Dict[str, List[float]] = defaultdict(list)
    pairs: List[tuple[float, float]] = []
    for r in records:
        bm = _safe_float(r.get("beta_mode_used"))
        bc = _safe_float(r.get("beta_cause_used"))
        if bm is None and bc is None:
            continue
        beta_val = (
            ((bm if bm is not None else 0.0) + (bc if bc is not None else 0.0))
            / (2.0 if bm is not None and bc is not None else 1.0)
        )
        by_mode[str(r.get("mode") or "unknown")].append(beta_val)
        by_cause[str(r.get("router_dominant_cause") or "unknown")].append(beta_val)
        ts = str(r.get("timestamp") or "")
        if ts:
            by_bucket[ts[:10]].append(beta_val)
        if r.get("success") is not None:
            pairs.append((1.0 if bool(r.get("success")) else 0.0, beta_val))

    return {
        "by_mode_avg": {k: (sum(v) / len(v)) if v else None for k, v in by_mode.items()},
        "by_cause_avg": {k: (sum(v) / len(v)) if v else None for k, v in by_cause.items()},
        "timeline": [{"bucket": k, "beta_avg": (sum(v) / len(v)) if v else None} for k, v in sorted(by_bucket.items())],
        "success_corr": pearson_corr([x for x, _ in pairs], [y for _, y in pairs]) if len(pairs) >= 2 else None,
    }


def summarize_beta_seq_meta(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode_base: Dict[str, List[float]] = defaultdict(list)
    by_mode_gain: Dict[str, List[float]] = defaultdict(list)
    by_cause_base: Dict[str, List[float]] = defaultdict(list)
    by_cause_gain: Dict[str, List[float]] = defaultdict(list)
    pairs: List[tuple[float, float]] = []
    for r in records:
        mode = str(r.get("mode") or "unknown")
        cause = str(r.get("router_dominant_cause") or "unknown")
        bm = _safe_float(r.get("base_beta_mode_used"))
        cm = _safe_float(r.get("base_beta_cause_used"))
        gm = _safe_float(r.get("beta_gain_mode_used"))
        gc = _safe_float(r.get("beta_gain_cause_used"))
        if bm is not None:
            by_mode_base[mode].append(bm)
        if gm is not None:
            by_mode_gain[mode].append(gm)
        if cm is not None:
            by_cause_base[cause].append(cm)
        if gc is not None:
            by_cause_gain[cause].append(gc)
        if r.get("success") is not None and bm is not None and gm is not None:
            pairs.append((1.0 if bool(r.get("success")) else 0.0, (bm + gm) / 2.0))
    return {
        "by_mode": {
            k: {
                "base_beta_avg": (sum(by_mode_base[k]) / len(by_mode_base[k])) if by_mode_base[k] else None,
                "beta_gain_avg": (sum(by_mode_gain[k]) / len(by_mode_gain[k])) if by_mode_gain[k] else None,
            }
            for k in sorted(set(list(by_mode_base.keys()) + list(by_mode_gain.keys())))
        },
        "by_cause": {
            k: {
                "base_beta_avg": (sum(by_cause_base[k]) / len(by_cause_base[k])) if by_cause_base[k] else None,
                "beta_gain_avg": (sum(by_cause_gain[k]) / len(by_cause_gain[k])) if by_cause_gain[k] else None,
            }
            for k in sorted(set(list(by_cause_base.keys()) + list(by_cause_gain.keys())))
        },
        "correlation": pearson_corr([x for x, _ in pairs], [y for _, y in pairs]) if len(pairs) >= 2 else None,
    }


def summarize_beta_seq_hyper_meta(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    mode_alpha: Dict[str, List[float]] = defaultdict(list)
    mode_decay: Dict[str, List[float]] = defaultdict(list)
    cause_alpha: Dict[str, List[float]] = defaultdict(list)
    cause_decay: Dict[str, List[float]] = defaultdict(list)
    alpha_pairs: List[tuple[float, float]] = []
    decay_pairs: List[tuple[float, float]] = []
    for r in records:
        mode = str(r.get("mode") or "unknown")
        cause = str(r.get("router_dominant_cause") or "unknown")
        am = _safe_float(r.get("alpha_mode_used"))
        dm = _safe_float(r.get("decay_mode_used"))
        ac = _safe_float(r.get("alpha_cause_used"))
        dc = _safe_float(r.get("decay_cause_used"))
        if am is not None:
            mode_alpha[mode].append(am)
            if r.get("success") is not None:
                alpha_pairs.append((1.0 if bool(r.get("success")) else 0.0, am))
        if dm is not None:
            mode_decay[mode].append(dm)
            if r.get("success") is not None:
                decay_pairs.append((1.0 if bool(r.get("success")) else 0.0, dm))
        if ac is not None:
            cause_alpha[cause].append(ac)
        if dc is not None:
            cause_decay[cause].append(dc)
    return {
        "by_mode": {
            k: {
                "alpha_avg": (sum(mode_alpha[k]) / len(mode_alpha[k])) if mode_alpha[k] else None,
                "decay_avg": (sum(mode_decay[k]) / len(mode_decay[k])) if mode_decay[k] else None,
            }
            for k in sorted(set(list(mode_alpha.keys()) + list(mode_decay.keys())))
        },
        "by_cause": {
            k: {
                "alpha_avg": (sum(cause_alpha[k]) / len(cause_alpha[k])) if cause_alpha[k] else None,
                "decay_avg": (sum(cause_decay[k]) / len(cause_decay[k])) if cause_decay[k] else None,
            }
            for k in sorted(set(list(cause_alpha.keys()) + list(cause_decay.keys())))
        },
        "alpha_success_corr": pearson_corr([x for x, _ in alpha_pairs], [y for _, y in alpha_pairs]) if len(alpha_pairs) >= 2 else None,
        "decay_success_corr": pearson_corr([x for x, _ in decay_pairs], [y for _, y in decay_pairs]) if len(decay_pairs) >= 2 else None,
    }


def summarize_step_sequence_patterns(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    top: Dict[str, Dict[str, float]] = {}
    patch_matrix: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in records:
        key = str(r.get("sequence_key") or "unknown")
        ok = bool(r.get("final_success"))
        strategy = str(r.get("patch_strategy") or "none")
        row = top.setdefault(key, {"success": 0.0, "fail": 0.0, "count": 0.0, "success_rate": 0.0})
        row["count"] += 1.0
        if ok:
            row["success"] += 1.0
        else:
            row["fail"] += 1.0
        patch_matrix[key][strategy] += 1

    for _, row in top.items():
        c = float(row.get("count", 0.0))
        s = float(row.get("success", 0.0))
        row["success_rate"] = (s / c) if c > 0 else 0.0

    top_sequences = [
        {"sequence_key": k, **v}
        for k, v in sorted(top.items(), key=lambda kv: (kv[1].get("success_rate", 0.0), kv[1].get("count", 0.0),), reverse=True)
    ][:20]
    return {
        "record_count": len(records),
        "top_sequences": top_sequences,
        "patch_matrix": {k: dict(v) for k, v in patch_matrix.items()},
    }


def summarize_step_interaction_patterns(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    edge_stats: Dict[str, Dict[str, float]] = {}
    edge_patch: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in records:
        edges = r.get("edges", [])
        if not isinstance(edges, list):
            continue
        strategy = str(r.get("patch_strategy") or "none")
        success = bool(r.get("success"))
        for edge in edges:
            edge_key = str(edge or "unknown")
            row = edge_stats.setdefault(edge_key, {"success": 0.0, "fail": 0.0, "count": 0.0, "success_rate": 0.0})
            row["count"] += 1.0
            if success:
                row["success"] += 1.0
            else:
                row["fail"] += 1.0
            edge_patch[edge_key][strategy] += 1
    for row in edge_stats.values():
        c = float(row.get("count", 0.0))
        s = float(row.get("success", 0.0))
        row["success_rate"] = (s / c) if c > 0 else 0.0
    top_edges = [
        {"edge": edge, **vals}
        for edge, vals in sorted(
            edge_stats.items(),
            key=lambda kv: (kv[1].get("success_rate", 0.0), kv[1].get("count", 0.0)),
            reverse=True,
        )[:30]
    ]
    edge_success_pairs = [
        (float(v.get("count", 0.0)), float(v.get("success_rate", 0.0)))
        for v in edge_stats.values()
        if float(v.get("count", 0.0)) > 0
    ]
    return {
        "record_count": len(records),
        "top_edges": top_edges,
        "edge_patch_matrix": {k: dict(v) for k, v in edge_patch.items()},
        "edge_success_rate_corr": (
            pearson_corr([x for x, _ in edge_success_pairs], [y for _, y in edge_success_pairs])
            if len(edge_success_pairs) >= 2
            else None
        ),
    }


def summarize_interaction_gamma_xp(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode: Dict[str, List[float]] = defaultdict(list)
    by_cause: Dict[str, List[float]] = defaultdict(list)
    timeline: Dict[str, List[float]] = defaultdict(list)
    pairs: List[tuple[float, float]] = []
    for r in records:
        g = _safe_float(r.get("gamma_final_used"))
        if g is None:
            continue
        mode = str(r.get("mode") or "unknown")
        cause = str(r.get("router_dominant_cause") or "unknown")
        ts = str(r.get("timestamp") or "")
        by_mode[mode].append(g)
        by_cause[cause].append(g)
        if ts:
            bucket = ts[:10]
            timeline[bucket].append(g)
        if r.get("success") is not None:
            pairs.append((g, 1.0 if bool(r.get("success")) else 0.0))
    return {
        "count": len([r for r in records if _safe_float(r.get("gamma_final_used")) is not None]),
        "by_mode": {k: (sum(v) / len(v)) if v else None for k, v in by_mode.items()},
        "by_cause": {k: (sum(v) / len(v)) if v else None for k, v in by_cause.items()},
        "timeline": [
            {"bucket": b, "gamma_avg": (sum(v) / len(v)) if v else None}
            for b, v in sorted(timeline.items())
        ],
        "success_corr": (
            pearson_corr([x for x, _ in pairs], [y for _, y in pairs]) if len(pairs) >= 2 else None
        ),
    }


def summarize_interaction_gamma_hyper(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode_alpha: Dict[str, List[float]] = defaultdict(list)
    by_mode_decay: Dict[str, List[float]] = defaultdict(list)
    by_cause_alpha: Dict[str, List[float]] = defaultdict(list)
    by_cause_decay: Dict[str, List[float]] = defaultdict(list)
    timeline_alpha: Dict[str, List[float]] = defaultdict(list)
    timeline_decay: Dict[str, List[float]] = defaultdict(list)
    alpha_pairs: List[tuple[float, float]] = []
    decay_pairs: List[tuple[float, float]] = []
    for r in records:
        mode = str(r.get("mode") or "unknown")
        cause = str(r.get("router_dominant_cause") or "unknown")
        a_m = _safe_float(r.get("gamma_alpha_mode_used"))
        d_m = _safe_float(r.get("gamma_decay_mode_used"))
        a_c = _safe_float(r.get("gamma_alpha_cause_used"))
        d_c = _safe_float(r.get("gamma_decay_cause_used"))
        if a_m is not None:
            by_mode_alpha[mode].append(a_m)
        if d_m is not None:
            by_mode_decay[mode].append(d_m)
        if a_c is not None:
            by_cause_alpha[cause].append(a_c)
        if d_c is not None:
            by_cause_decay[cause].append(d_c)
        ts = str(r.get("timestamp") or "")
        if ts:
            bucket = ts[:10]
            if a_m is not None:
                timeline_alpha[bucket].append(a_m)
            if d_m is not None:
                timeline_decay[bucket].append(d_m)
        if r.get("success") is not None:
            y = 1.0 if bool(r.get("success")) else 0.0
            if a_m is not None:
                alpha_pairs.append((a_m, y))
            if d_m is not None:
                decay_pairs.append((d_m, y))
    return {
        "by_mode": {
            k: {
                "alpha_avg": (sum(by_mode_alpha[k]) / len(by_mode_alpha[k])) if by_mode_alpha[k] else None,
                "decay_avg": (sum(by_mode_decay[k]) / len(by_mode_decay[k])) if by_mode_decay[k] else None,
            }
            for k in sorted(set(list(by_mode_alpha.keys()) + list(by_mode_decay.keys())))
        },
        "by_cause": {
            k: {
                "alpha_avg": (sum(by_cause_alpha[k]) / len(by_cause_alpha[k])) if by_cause_alpha[k] else None,
                "decay_avg": (sum(by_cause_decay[k]) / len(by_cause_decay[k])) if by_cause_decay[k] else None,
            }
            for k in sorted(set(list(by_cause_alpha.keys()) + list(by_cause_decay.keys())))
        },
        "timeline": [
            {
                "bucket": b,
                "alpha_avg": (sum(timeline_alpha[b]) / len(timeline_alpha[b])) if timeline_alpha[b] else None,
                "decay_avg": (sum(timeline_decay[b]) / len(timeline_decay[b])) if timeline_decay[b] else None,
            }
            for b in sorted(set(list(timeline_alpha.keys()) + list(timeline_decay.keys())))
        ],
        "alpha_success_corr": (
            pearson_corr([x for x, _ in alpha_pairs], [y for _, y in alpha_pairs])
            if len(alpha_pairs) >= 2
            else None
        ),
        "decay_success_corr": (
            pearson_corr([x for x, _ in decay_pairs], [y for _, y in decay_pairs])
            if len(decay_pairs) >= 2
            else None
        ),
    }


def summarize_interaction_gamma_reward(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {"success": [], "failure": [], "drift": [], "violation": []}
    )
    by_cause: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {"success": [], "failure": [], "drift": [], "violation": []}
    )
    timeline: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {"success": [], "failure": [], "drift": [], "violation": []}
    )
    pairs: List[tuple[float, float]] = []
    for r in records:
        mode = str(r.get("mode") or "unknown")
        cause = str(r.get("router_dominant_cause") or "unknown")
        gs = _safe_float(r.get("gamma_reward_success_used"))
        gf = _safe_float(r.get("gamma_reward_failure_used"))
        gd = _safe_float(r.get("gamma_reward_drift_used"))
        gv = _safe_float(r.get("gamma_reward_violation_used"))
        if gs is not None:
            by_mode[mode]["success"].append(gs)
            by_cause[cause]["success"].append(gs)
        if gf is not None:
            by_mode[mode]["failure"].append(gf)
            by_cause[cause]["failure"].append(gf)
        if gd is not None:
            by_mode[mode]["drift"].append(gd)
            by_cause[cause]["drift"].append(gd)
        if gv is not None:
            by_mode[mode]["violation"].append(gv)
            by_cause[cause]["violation"].append(gv)
        ts = str(r.get("timestamp") or "")
        if ts:
            bucket = ts[:10]
            if gs is not None:
                timeline[bucket]["success"].append(gs)
            if gf is not None:
                timeline[bucket]["failure"].append(gf)
            if gd is not None:
                timeline[bucket]["drift"].append(gd)
            if gv is not None:
                timeline[bucket]["violation"].append(gv)
        if r.get("success") is not None and gs is not None:
            pairs.append((gs, 1.0 if bool(r.get("success")) else 0.0))

    def _avg_map(source: Mapping[str, Mapping[str, List[float]]]) -> Dict[str, Dict[str, Optional[float]]]:
        out: Dict[str, Dict[str, Optional[float]]] = {}
        for key, vals in source.items():
            out[key] = {
                "success_gain_avg": (sum(vals["success"]) / len(vals["success"])) if vals["success"] else None,
                "failure_gain_avg": (sum(vals["failure"]) / len(vals["failure"])) if vals["failure"] else None,
                "drift_gain_avg": (sum(vals["drift"]) / len(vals["drift"])) if vals["drift"] else None,
                "violation_gain_avg": (sum(vals["violation"]) / len(vals["violation"])) if vals["violation"] else None,
            }
        return out

    return {
        "by_mode": _avg_map(by_mode),
        "by_cause": _avg_map(by_cause),
        "timeline": [
            {
                "bucket": b,
                "success_gain_avg": (sum(v["success"]) / len(v["success"])) if v["success"] else None,
                "failure_gain_avg": (sum(v["failure"]) / len(v["failure"])) if v["failure"] else None,
                "drift_gain_avg": (sum(v["drift"]) / len(v["drift"])) if v["drift"] else None,
                "violation_gain_avg": (sum(v["violation"]) / len(v["violation"])) if v["violation"] else None,
            }
            for b, v in sorted(timeline.items())
        ],
        "success_corr": (
            pearson_corr([x for x, _ in pairs], [y for _, y in pairs]) if len(pairs) >= 2 else None
        ),
    }


def summarize_interaction_gamma_reward_hyper(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {
            "alpha_success": [],
            "decay_success": [],
            "alpha_failure": [],
            "decay_failure": [],
            "alpha_drift": [],
            "decay_drift": [],
            "alpha_violation": [],
            "decay_violation": [],
        }
    )
    by_cause: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {
            "alpha_success": [],
            "decay_success": [],
            "alpha_failure": [],
            "decay_failure": [],
            "alpha_drift": [],
            "decay_drift": [],
            "alpha_violation": [],
            "decay_violation": [],
        }
    )
    timeline: Dict[str, Dict[str, List[float]]] = defaultdict(
        lambda: {
            "alpha_success": [],
            "decay_success": [],
            "alpha_failure": [],
            "decay_failure": [],
            "alpha_drift": [],
            "decay_drift": [],
            "alpha_violation": [],
            "decay_violation": [],
        }
    )
    corr_pairs: List[tuple[float, float]] = []
    for r in records:
        mode = str(r.get("mode") or "unknown")
        cause = str(r.get("router_dominant_cause") or "unknown")
        vals = {
            "alpha_success": _safe_float(r.get("reward_alpha_success_used")),
            "decay_success": _safe_float(r.get("reward_decay_success_used")),
            "alpha_failure": _safe_float(r.get("reward_alpha_failure_used")),
            "decay_failure": _safe_float(r.get("reward_decay_failure_used")),
            "alpha_drift": _safe_float(r.get("reward_alpha_drift_used")),
            "decay_drift": _safe_float(r.get("reward_decay_drift_used")),
            "alpha_violation": _safe_float(r.get("reward_alpha_violation_used")),
            "decay_violation": _safe_float(r.get("reward_decay_violation_used")),
        }
        for k, v in vals.items():
            if v is not None:
                by_mode[mode][k].append(v)
                by_cause[cause][k].append(v)
        ts = str(r.get("timestamp") or "")
        if ts:
            bucket = ts[:10]
            for k, v in vals.items():
                if v is not None:
                    timeline[bucket][k].append(v)
        if r.get("success") is not None and vals["alpha_success"] is not None:
            corr_pairs.append((float(vals["alpha_success"]), 1.0 if bool(r.get("success")) else 0.0))

    def _avg_block(src: Mapping[str, Mapping[str, List[float]]]) -> Dict[str, Dict[str, Optional[float]]]:
        out: Dict[str, Dict[str, Optional[float]]] = {}
        for key, row in src.items():
            out[key] = {f"{k}_avg": (sum(v) / len(v)) if v else None for k, v in row.items()}
        return out

    return {
        "by_mode": _avg_block(by_mode),
        "by_cause": _avg_block(by_cause),
        "timeline": [
            {
                "bucket": b,
                **{f"{k}_avg": (sum(v) / len(v)) if v else None for k, v in vals.items()},
            }
            for b, vals in sorted(timeline.items())
        ],
        "success_corr": (
            pearson_corr([x for x, _ in corr_pairs], [y for _, y in corr_pairs])
            if len(corr_pairs) >= 2
            else None
        ),
    }


def summarize_multi_condition_fusion(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_mode: Dict[str, List[float]] = defaultdict(list)
    by_cause: Dict[str, List[float]] = defaultdict(list)
    combo_counts: Dict[str, Dict[str, float]] = defaultdict(lambda: {"count": 0.0, "success": 0.0})
    timeline: Dict[str, List[float]] = defaultdict(list)
    pairs: List[tuple[float, float]] = []
    for r in records:
        fusion_prior = _safe_float(r.get("fusion_prior_used"))
        if fusion_prior is None:
            continue
        mode = str(r.get("fusion_mode_used") or r.get("mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        by_mode[mode].append(fusion_prior)
        by_cause[cause].append(fusion_prior)
        combo_counts[combo]["count"] += 1.0
        if bool(r.get("success")):
            combo_counts[combo]["success"] += 1.0
        ts = str(r.get("timestamp") or "")
        if ts:
            timeline[ts[:10]].append(fusion_prior)
        if r.get("success") is not None:
            pairs.append((fusion_prior, 1.0 if bool(r.get("success")) else 0.0))
    transition_priors = [
        _safe_float(r.get("fusion_transition_prior_used"))
        for r in records
        if _safe_float(r.get("fusion_transition_prior_used")) is not None
    ]
    top_combinations = []
    for combo, stat in combo_counts.items():
        c = float(stat.get("count", 0.0))
        s = float(stat.get("success", 0.0))
        top_combinations.append(
            {
                "combo": combo,
                "count": c,
                "success": s,
                "success_rate": (s / c) if c > 0 else 0.0,
            }
        )
    top_combinations.sort(key=lambda x: (x["success_rate"], x["count"]), reverse=True)
    return {
        "count": len([r for r in records if _safe_float(r.get("fusion_prior_used")) is not None]),
        "fusion_by_mode": {k: (sum(v) / len(v)) if v else None for k, v in by_mode.items()},
        "fusion_by_cause": {k: (sum(v) / len(v)) if v else None for k, v in by_cause.items()},
        "fusion_timeline": [
            {"bucket": b, "fusion_prior_avg": (sum(v) / len(v)) if v else None}
            for b, v in sorted(timeline.items())
        ],
        "fusion_top_combinations": top_combinations[:20],
        "fusion_success_corr": (
            pearson_corr([x for x, _ in pairs], [y for _, y in pairs]) if len(pairs) >= 2 else None
        ),
        "fusion_transition_influence": (
            (sum(float(x) for x in transition_priors) / len(transition_priors))
            if transition_priors
            else None
        ),
    }


def summarize_fusion_clusters(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [r for r in records if _safe_float(r.get("fusion_prior_used")) is not None]
    if not rows:
        return {
            "total_clusters": 0,
            "largest_cluster": "",
            "highest_success_cluster": "",
            "density_rank": [],
            "cluster_mode_distribution": {},
            "cluster_cause_distribution": {},
        }
    modes = sorted({str(r.get("fusion_mode_used") or r.get("mode") or "unknown") for r in rows})
    causes = sorted({str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown") for r in rows})
    mode_idx = {m: i for i, m in enumerate(modes)}
    cause_idx = {c: i for i, c in enumerate(causes)}
    combos: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        mode = str(r.get("fusion_mode_used") or r.get("mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        key = f"{mode}|{cause}|{terms}"
        c = combos.setdefault(
            key,
            {"mode": mode, "cause": cause, "terms": terms, "count": 0.0, "success": 0.0},
        )
        c["count"] += 1.0
        if bool(r.get("success")):
            c["success"] += 1.0
    points = []
    for c in combos.values():
        count = float(c.get("count", 0.0))
        succ = float(c.get("success", 0.0))
        points.append(
            {
                "mode": c["mode"],
                "cause": c["cause"],
                "terms": c["terms"],
                "x": mode_idx.get(c["mode"], -1),
                "y": cause_idx.get(c["cause"], -1),
                "count": count,
                "success_rate": (succ / count) if count > 0 else 0.0,
            }
        )
    clusters = detect_fusion_clusters(points, min_samples=3, eps=0.18).get("clusters", [])
    if not clusters:
        return {
            "total_clusters": 0,
            "largest_cluster": "",
            "highest_success_cluster": "",
            "density_rank": [],
            "cluster_mode_distribution": {},
            "cluster_cause_distribution": {},
        }
    largest = max(clusters, key=lambda x: float(x.get("size", 0.0)))
    highest = max(clusters, key=lambda x: float(x.get("avg_success_rate", 0.0)))
    density_rank = [
        {"cluster_id": c.get("cluster_id"), "density": c.get("density"), "size": c.get("size")}
        for c in sorted(clusters, key=lambda x: float(x.get("density", 0.0)), reverse=True)
    ]
    mode_dist: Dict[str, int] = defaultdict(int)
    cause_dist: Dict[str, int] = defaultdict(int)
    for c in clusters:
        for m in c.get("dominant_modes", []) or []:
            mode_dist[str(m)] += 1
        for cc in c.get("dominant_causes", []) or []:
            cause_dist[str(cc)] += 1
    return {
        "total_clusters": len(clusters),
        "largest_cluster": str(largest.get("cluster_id") or ""),
        "highest_success_cluster": str(highest.get("cluster_id") or ""),
        "density_rank": density_rank,
        "cluster_mode_distribution": dict(mode_dist),
        "cluster_cause_distribution": dict(cause_dist),
    }


def summarize_fusion_transitions(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [r for r in records if _safe_float(r.get("fusion_prior_used")) is not None]
    if not rows:
        return {
            "total_transitions": 0,
            "major_transitions": [],
            "cluster_involved": [],
            "fusion_transitions": [],
        }

    bucket_combo_stats: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: {"count": 0.0, "success": 0.0})
    )
    for r in rows:
        ts = str(r.get("timestamp") or "")
        bucket = ts[:10] if len(ts) >= 10 else ""
        if not bucket:
            continue
        mode = str(r.get("fusion_mode_used") or r.get("mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        bucket_combo_stats[bucket][combo]["count"] += 1.0
        if bool(r.get("success")):
            bucket_combo_stats[bucket][combo]["success"] += 1.0

    timeline: List[Dict[str, Any]] = []
    for b in sorted(bucket_combo_stats.keys()):
        best_combo = ""
        best_count = -1.0
        best_success = 0.0
        for combo, st in bucket_combo_stats[b].items():
            c = float(st.get("count", 0.0))
            s = float(st.get("success", 0.0))
            if c > best_count:
                best_combo = combo
                best_count = c
                best_success = s
        timeline.append(
            {
                "bucket": b,
                "top_combo": best_combo,
                "count": best_count if best_count >= 0 else 0.0,
                "success_rate": (best_success / best_count) if best_count > 0 else 0.0,
            }
        )

    transitions = detect_fusion_transitions(
        timeline,
        min_delta=0.12,
        min_count_jump=4.0,
    ).get("fusion_transitions", [])
    major_transitions = sorted(
        transitions,
        key=lambda t: abs(_safe_float(t.get("success_delta")) or 0.0),
        reverse=True,
    )[:10]

    cluster_summary = summarize_fusion_clusters(records)
    cluster_modes = set(cluster_summary.get("cluster_mode_distribution", {}).keys())
    cluster_causes = set(cluster_summary.get("cluster_cause_distribution", {}).keys())
    cluster_involved: List[Dict[str, Any]] = []
    for t in transitions:
        after = str(t.get("after") or "")
        parts = after.split("|", 2)
        mode = parts[0] if len(parts) > 0 else ""
        cause = parts[1] if len(parts) > 1 else ""
        if mode in cluster_modes or cause in cluster_causes:
            cluster_involved.append(t)

    return {
        "total_transitions": len(transitions),
        "major_transitions": major_transitions,
        "cluster_involved": cluster_involved[:20],
        "fusion_transitions": transitions,
    }


def summarize_fusion_stability(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    values = [
        _safe_float(r.get("fusion_stability_index"))
        for r in records
        if _safe_float(r.get("fusion_stability_index")) is not None
    ]
    values = [float(v) for v in values if v is not None]
    if not values:
        return {"mean_index": None, "recent_index": None, "stability_trend": "flat"}
    mean_index = sum(values) / len(values)
    recent_index = values[-1]
    half = max(1, len(values) // 2)
    left = values[:half]
    right = values[half:]
    left_avg = (sum(left) / len(left)) if left else mean_index
    right_avg = (sum(right) / len(right)) if right else mean_index
    if right_avg - left_avg > 0.02:
        trend = "up"
    elif left_avg - right_avg > 0.02:
        trend = "down"
    else:
        trend = "flat"
    return {
        "mean_index": mean_index,
        "recent_index": recent_index,
        "stability_trend": trend,
    }


def summarize_fusion_stable_patterns(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [r for r in records if _safe_float(r.get("fusion_prior_used")) is not None]
    if not rows:
        return {
            "top_pattern": None,
            "pattern_stability_curve": [],
            "pattern_support_by_cluster": {},
            "mean_prior": None,
            "latest_prior": None,
            "top_pattern_history": [],
            "stable_patterns": [],
            "avg_temporal_weight": None,
            "latest_final_prior": None,
            "dominant_pattern_over_time": [],
            "latest_drift": None,
            "drift_trend": "flat",
            "is_declining": False,
            "predicted_stability": None,
            "confidence": None,
            "avg_forecast_prior": None,
            "latest_forecast_prior": None,
            "correlation_with_success": None,
            "avg_forecast_prior_raw": None,
            "latest_forecast_prior_raw": None,
            "avg_forecast_stability": None,
            "latest_forecast_stability": None,
            "forecast_volatility": None,
            "damping_avg": None,
            "global_stability_avg": None,
            "global_stability_latest": None,
            "global_stability_class_distribution": {},
            "global_stability_trend": "flat",
        }

    # Build cluster inputs
    modes = sorted({str(r.get("fusion_mode_used") or r.get("mode") or "unknown") for r in rows})
    causes = sorted({str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown") for r in rows})
    mode_idx = {m: i for i, m in enumerate(modes)}
    cause_idx = {c: i for i, c in enumerate(causes)}
    combos: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        mode = str(r.get("fusion_mode_used") or r.get("mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        key = f"{mode}|{cause}|{terms}"
        c = combos.setdefault(
            key,
            {"mode": mode, "cause": cause, "terms": terms, "count": 0.0, "success": 0.0},
        )
        c["count"] += 1.0
        if bool(r.get("success")):
            c["success"] += 1.0
    points = []
    for c in combos.values():
        count = float(c.get("count", 0.0))
        succ = float(c.get("success", 0.0))
        points.append(
            {
                "mode": c["mode"],
                "cause": c["cause"],
                "terms": c["terms"],
                "x": mode_idx.get(c["mode"], -1),
                "y": cause_idx.get(c["cause"], -1),
                "count": count,
                "success_rate": (succ / count) if count > 0 else 0.0,
            }
        )
    clusters = detect_fusion_clusters(points, min_samples=3, eps=0.18).get("clusters", [])

    # Build transitions from timeline
    bucket_combo_stats: Dict[str, Dict[str, Dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: {"count": 0.0, "success": 0.0})
    )
    for r in rows:
        ts = str(r.get("timestamp") or "")
        bucket = ts[:10] if len(ts) >= 10 else ""
        if not bucket:
            continue
        mode = str(r.get("fusion_mode_used") or r.get("mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        terms = str(r.get("fusion_terms_used") or "none")
        combo = f"{mode}|{cause}|{terms}"
        bucket_combo_stats[bucket][combo]["count"] += 1.0
        if bool(r.get("success")):
            bucket_combo_stats[bucket][combo]["success"] += 1.0
    timeline: List[Dict[str, Any]] = []
    for b in sorted(bucket_combo_stats.keys()):
        best_combo = ""
        best_count = -1.0
        best_success = 0.0
        for combo, st in bucket_combo_stats[b].items():
            c = float(st.get("count", 0.0))
            s = float(st.get("success", 0.0))
            if c > best_count:
                best_combo = combo
                best_count = c
                best_success = s
        timeline.append(
            {
                "bucket": b,
                "top_combo": best_combo,
                "count": best_count if best_count >= 0 else 0.0,
                "success_rate": (best_success / best_count) if best_count > 0 else 0.0,
            }
        )
    transitions = detect_fusion_transitions(timeline, min_delta=0.12, min_count_jump=4.0).get(
        "fusion_transitions", []
    )

    stability = summarize_fusion_stability(rows)
    stability_index = float(stability.get("recent_index") or stability.get("mean_index") or 0.0)
    stable_patterns = compute_stable_patterns(
        clusters=clusters,
        transitions=transitions,
        stability_index=stability_index,
        success_series=[float(t.get("success_rate") or 0.0) for t in timeline],
        top_n=3,
    ).get("stable_patterns", [])

    pattern_stability_curve = [
        {"bucket": t.get("bucket"), "success_rate": t.get("success_rate")}
        for t in timeline[-30:]
    ]
    support_by_cluster = {
        str(p.get("cluster_ref") or ""): float(p.get("transition_support") or 0.0)
        for p in stable_patterns
    }
    prior_values = [
        _safe_float(r.get("fusion_stable_pattern_prior_used"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_prior_used")) is not None
    ]
    top_pattern_history = [
        {
            "timestamp": str(r.get("timestamp") or ""),
            "top_pattern_id": str(r.get("fusion_stable_pattern_top_id") or ""),
        }
        for r in rows[-30:]
        if str(r.get("fusion_stable_pattern_top_id") or "")
    ]
    temporal_weight_values = [
        _safe_float(r.get("fusion_stable_pattern_temporal_weight"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_temporal_weight")) is not None
    ]
    final_prior_values = [
        _safe_float(r.get("fusion_stable_pattern_final_prior"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_final_prior")) is not None
    ]
    dominant_pattern_over_time = [
        {
            "timestamp": str(r.get("timestamp") or ""),
            "pattern_id": str(r.get("fusion_stable_pattern_top_id") or ""),
            "temporal_weight": _safe_float(r.get("fusion_stable_pattern_temporal_weight")),
            "final_prior": _safe_float(r.get("fusion_stable_pattern_final_prior")),
        }
        for r in rows[-30:]
        if str(r.get("fusion_stable_pattern_top_id") or "")
    ]
    drift_values = [
        _safe_float(r.get("fusion_stable_pattern_drift"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_drift")) is not None
    ]
    forecast_values = [
        _safe_float(r.get("fusion_stable_pattern_forecast"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_forecast")) is not None
    ]
    forecast_prior_values = [
        _safe_float(r.get("fusion_stable_pattern_forecast_prior_used"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_forecast_prior_used")) is not None
    ]
    forecast_prior_raw_values = [
        _safe_float(r.get("fusion_stable_pattern_forecast_prior_raw"))
        for r in rows
        if _safe_float(r.get("fusion_stable_pattern_forecast_prior_raw")) is not None
    ]
    forecast_stability_values = [
        _safe_float(r.get("fusion_forecast_stability_index"))
        for r in rows
        if _safe_float(r.get("fusion_forecast_stability_index")) is not None
    ]
    global_stability_values = [
        _safe_float(r.get("fusion_global_stability"))
        for r in rows
        if _safe_float(r.get("fusion_global_stability")) is not None
    ]
    propagation_bias_values = [
        _safe_float(r.get("fusion_propagation_bias"))
        for r in rows
        if _safe_float(r.get("fusion_propagation_bias")) is not None
    ]
    mini_policy_bias_values = [
        _safe_float(r.get("fusion_mini_policy_bias"))
        for r in rows
        if _safe_float(r.get("fusion_mini_policy_bias")) is not None
    ]
    step_policy_bias_values = [
        _safe_float(r.get("fusion_step_policy_bias"))
        for r in rows
        if _safe_float(r.get("fusion_step_policy_bias")) is not None
    ]
    mode_bias_values = [
        _safe_float(r.get("fusion_mode_bias"))
        for r in rows
        if _safe_float(r.get("fusion_mode_bias")) is not None
    ]
    score_after_propagation_values = [
        _safe_float(r.get("fusion_score_after_propagation"))
        for r in rows
        if _safe_float(r.get("fusion_score_after_propagation")) is not None
    ]
    score_after_policy_distribution_values = [
        _safe_float(r.get("fusion_score_after_policy_distribution"))
        for r in rows
        if _safe_float(r.get("fusion_score_after_policy_distribution")) is not None
    ]
    temporal_weight_values = [
        _safe_float(r.get("fusion_propagation_temporal_weight"))
        for r in rows
        if _safe_float(r.get("fusion_propagation_temporal_weight")) is not None
    ]
    mini_policy_bias_final_values = [
        _safe_float(r.get("fusion_mini_policy_bias_final"))
        for r in rows
        if _safe_float(r.get("fusion_mini_policy_bias_final")) is not None
    ]
    step_policy_bias_final_values = [
        _safe_float(r.get("fusion_step_policy_bias_final"))
        for r in rows
        if _safe_float(r.get("fusion_step_policy_bias_final")) is not None
    ]
    mode_policy_bias_final_values = [
        _safe_float(r.get("fusion_mode_policy_bias_final"))
        for r in rows
        if _safe_float(r.get("fusion_mode_policy_bias_final")) is not None
    ]
    distribution_reward_values = [
        _safe_float(r.get("fusion_distribution_reward"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_reward")) is not None
    ]
    distribution_xp_values = [
        _safe_float(r.get("fusion_distribution_xp"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp")) is not None
    ]
    distribution_xp_boost_values = [
        _safe_float(r.get("fusion_distribution_xp_boost"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_boost")) is not None
    ]
    score_after_distribution_xp_values = [
        _safe_float(r.get("fusion_score_after_distribution_xp"))
        for r in rows
        if _safe_float(r.get("fusion_score_after_distribution_xp")) is not None
    ]
    distribution_xp_alpha_values = [
        _safe_float(r.get("fusion_distribution_xp_alpha"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_alpha")) is not None
    ]
    distribution_xp_decay_values = [
        _safe_float(r.get("fusion_distribution_xp_decay"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_decay")) is not None
    ]
    distribution_xp_alpha_gated_values = [
        _safe_float(r.get("fusion_distribution_xp_alpha_gated"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_alpha_gated")) is not None
    ]
    distribution_xp_decay_gated_values = [
        _safe_float(r.get("fusion_distribution_xp_decay_gated"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_decay_gated")) is not None
    ]
    distribution_xp_boost_gated_values = [
        _safe_float(r.get("fusion_distribution_xp_boost_gated"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_boost_gated")) is not None
    ]
    distribution_xp_alpha_regime_values = [
        _safe_float(r.get("fusion_distribution_xp_alpha_regime"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_alpha_regime")) is not None
    ]
    distribution_xp_decay_regime_values = [
        _safe_float(r.get("fusion_distribution_xp_decay_regime"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_decay_regime")) is not None
    ]
    distribution_xp_boost_regime_values = [
        _safe_float(r.get("fusion_distribution_xp_boost_regime"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_boost_regime")) is not None
    ]
    distribution_xp_adapted_values = [
        _safe_float(r.get("fusion_distribution_xp_adapted"))
        for r in rows
        if _safe_float(r.get("fusion_distribution_xp_adapted")) is not None
    ]
    xp_stability_index_values = [
        _safe_float(r.get("fusion_xp_stability_index"))
        for r in rows
        if _safe_float(r.get("fusion_xp_stability_index")) is not None
    ]
    score_after_xp_stability_gate_values = [
        _safe_float(r.get("fusion_score_after_xp_stability_gate"))
        for r in rows
        if _safe_float(r.get("fusion_score_after_xp_stability_gate")) is not None
    ]
    score_after_xp_regime_values = [
        _safe_float(r.get("fusion_score_after_xp_regime"))
        for r in rows
        if _safe_float(r.get("fusion_score_after_xp_regime")) is not None
    ]
    regime_counts: Dict[str, int] = defaultdict(int)
    for r in rows:
        rg = str(r.get("fusion_xp_regime") or "").strip()
        if rg:
            regime_counts[rg] += 1
    score_after_distribution_xp_adapted_values = [
        _safe_float(r.get("fusion_score_after_distribution_xp_adapted"))
        for r in rows
        if _safe_float(r.get("fusion_score_after_distribution_xp_adapted")) is not None
    ]
    class_distribution: Dict[str, int] = defaultdict(int)
    for r in rows:
        cls = str(r.get("fusion_global_stability_class") or "")
        if cls:
            class_distribution[cls] += 1
    global_stability_trend = "flat"
    if len(global_stability_values) >= 2:
        half = max(1, len(global_stability_values) // 2)
        left_avg = sum(float(v) for v in global_stability_values[:half]) / max(1, len(global_stability_values[:half]))
        right_avg = sum(float(v) for v in global_stability_values[half:]) / max(1, len(global_stability_values[half:]))
        if (right_avg - left_avg) > 0.02:
            global_stability_trend = "up"
        elif (left_avg - right_avg) > 0.02:
            global_stability_trend = "down"
    x_for_corr: List[float] = []
    y_for_corr: List[float] = []
    for r in rows:
        x = _safe_float(r.get("fusion_stable_pattern_forecast_prior_used"))
        s = r.get("success")
        if x is None or s is None:
            continue
        x_for_corr.append(float(x))
        y_for_corr.append(1.0 if bool(s) else 0.0)
    corr_forecast = pearson_corr(x_for_corr, y_for_corr) if len(x_for_corr) >= 2 else None
    x_prop_corr: List[float] = []
    y_prop_corr: List[float] = []
    for r in rows:
        x = _safe_float(r.get("fusion_propagation_bias"))
        s = r.get("success")
        if x is None or s is None:
            continue
        x_prop_corr.append(float(x))
        y_prop_corr.append(1.0 if bool(s) else 0.0)
    corr_propagation = pearson_corr(x_prop_corr, y_prop_corr) if len(x_prop_corr) >= 2 else None
    x_dist_corr: List[float] = []
    y_dist_corr: List[float] = []
    for r in rows:
        x = _safe_float(r.get("fusion_mini_policy_bias"))
        s = r.get("success")
        if x is None or s is None:
            continue
        x_dist_corr.append(float(x))
        y_dist_corr.append(1.0 if bool(s) else 0.0)
    corr_distribution = pearson_corr(x_dist_corr, y_dist_corr) if len(x_dist_corr) >= 2 else None
    x_boost_corr: List[float] = []
    y_boost_corr: List[float] = []
    for r in rows:
        x = _safe_float(r.get("fusion_distribution_xp_boost"))
        s = r.get("success")
        if x is None or s is None:
            continue
        x_boost_corr.append(float(x))
        y_boost_corr.append(1.0 if bool(s) else 0.0)
    corr_xp_boost = pearson_corr(x_boost_corr, y_boost_corr) if len(x_boost_corr) >= 2 else None
    drift_trend = "flat"
    if len(drift_values) >= 2:
        half = max(1, len(drift_values) // 2)
        left_avg = sum(float(v) for v in drift_values[:half]) / max(1, len(drift_values[:half]))
        right_avg = sum(float(v) for v in drift_values[half:]) / max(1, len(drift_values[half:]))
        if (right_avg - left_avg) > 0.02:
            drift_trend = "up"
        elif (left_avg - right_avg) > 0.02:
            drift_trend = "down"

    return {
        "top_pattern": stable_patterns[0] if stable_patterns else None,
        "pattern_stability_curve": pattern_stability_curve,
        "pattern_support_by_cluster": support_by_cluster,
        "mean_prior": ((sum(float(v) for v in prior_values) / len(prior_values)) if prior_values else None),
        "latest_prior": (float(prior_values[-1]) if prior_values else None),
        "top_pattern_history": top_pattern_history,
        "stable_patterns": stable_patterns,
        "avg_temporal_weight": (
            (sum(float(v) for v in temporal_weight_values) / len(temporal_weight_values))
            if temporal_weight_values
            else None
        ),
        "latest_final_prior": (float(final_prior_values[-1]) if final_prior_values else None),
        "dominant_pattern_over_time": dominant_pattern_over_time,
        "latest_drift": (float(drift_values[-1]) if drift_values else None),
        "drift_trend": drift_trend,
        "is_declining": (bool(drift_values) and float(drift_values[-1]) < -0.15),
        "predicted_stability": (
            (sum(float(v) for v in forecast_values) / len(forecast_values)) if forecast_values else None
        ),
        "confidence": (
            (sum(float(v) for v in forecast_values) / len(forecast_values)) if forecast_values else None
        ),
        "avg_forecast_prior": (
            (sum(float(v) for v in forecast_prior_values) / len(forecast_prior_values))
            if forecast_prior_values
            else None
        ),
        "latest_forecast_prior": (
            float(forecast_prior_values[-1]) if forecast_prior_values else None
        ),
        "correlation_with_success": corr_forecast,
        "avg_forecast_prior_raw": (
            (sum(float(v) for v in forecast_prior_raw_values) / len(forecast_prior_raw_values))
            if forecast_prior_raw_values
            else None
        ),
        "latest_forecast_prior_raw": (
            float(forecast_prior_raw_values[-1]) if forecast_prior_raw_values else None
        ),
        "avg_forecast_stability": (
            (sum(float(v) for v in forecast_stability_values) / len(forecast_stability_values))
            if forecast_stability_values
            else None
        ),
        "latest_forecast_stability": (
            float(forecast_stability_values[-1]) if forecast_stability_values else None
        ),
        "forecast_volatility": (
            (max(float(v) for v in forecast_stability_values) - min(float(v) for v in forecast_stability_values))
            if forecast_stability_values
            else None
        ),
        "damping_avg": (
            (
                (
                    sum(float(v) for v in forecast_prior_raw_values) / len(forecast_prior_raw_values)
                )
                - (
                    sum(float(v) for v in forecast_prior_values) / len(forecast_prior_values)
                )
            )
            if forecast_prior_raw_values and forecast_prior_values
            else None
        ),
        "global_stability_avg": (
            (sum(float(v) for v in global_stability_values) / len(global_stability_values))
            if global_stability_values
            else None
        ),
        "global_stability_latest": (
            float(global_stability_values[-1]) if global_stability_values else None
        ),
        "global_stability_class_distribution": dict(class_distribution),
        "global_stability_trend": global_stability_trend,
        "avg_propagation_bias": (
            (sum(float(v) for v in propagation_bias_values) / len(propagation_bias_values))
            if propagation_bias_values
            else None
        ),
        "latest_propagation_bias": (
            float(propagation_bias_values[-1]) if propagation_bias_values else None
        ),
        "avg_score_after_propagation": (
            (
                sum(float(v) for v in score_after_propagation_values)
                / len(score_after_propagation_values)
            )
            if score_after_propagation_values
            else None
        ),
        "propagation_success_corr": corr_propagation,
        "avg_mini_policy_bias": (
            (sum(float(v) for v in mini_policy_bias_values) / len(mini_policy_bias_values))
            if mini_policy_bias_values
            else None
        ),
        "avg_step_policy_bias": (
            (sum(float(v) for v in step_policy_bias_values) / len(step_policy_bias_values))
            if step_policy_bias_values
            else None
        ),
        "avg_mode_bias": (
            (sum(float(v) for v in mode_bias_values) / len(mode_bias_values))
            if mode_bias_values
            else None
        ),
        "avg_score_after_policy_distribution": (
            (
                sum(float(v) for v in score_after_policy_distribution_values)
                / len(score_after_policy_distribution_values)
            )
            if score_after_policy_distribution_values
            else None
        ),
        "distribution_success_corr": corr_distribution,
        "temporal_weight_avg": (
            (sum(float(v) for v in temporal_weight_values) / len(temporal_weight_values))
            if temporal_weight_values
            else None
        ),
        "temporal_weight_latest": (
            float(temporal_weight_values[-1]) if temporal_weight_values else None
        ),
        "distribution_strength_trend": (
            (
                (
                    sum(float(v) for v in mini_policy_bias_final_values[-10:])
                    / max(1, len(mini_policy_bias_final_values[-10:]))
                )
                - (
                    sum(float(v) for v in mini_policy_bias_values[-10:])
                    / max(1, len(mini_policy_bias_values[-10:]))
                )
            )
            if mini_policy_bias_final_values and mini_policy_bias_values
            else None
        ),
        "avg_mini_policy_bias_final": (
            (sum(float(v) for v in mini_policy_bias_final_values) / len(mini_policy_bias_final_values))
            if mini_policy_bias_final_values
            else None
        ),
        "avg_step_policy_bias_final": (
            (sum(float(v) for v in step_policy_bias_final_values) / len(step_policy_bias_final_values))
            if step_policy_bias_final_values
            else None
        ),
        "avg_mode_policy_bias_final": (
            (sum(float(v) for v in mode_policy_bias_final_values) / len(mode_policy_bias_final_values))
            if mode_policy_bias_final_values
            else None
        ),
        "avg_distribution_reward": (
            (sum(float(v) for v in distribution_reward_values) / len(distribution_reward_values))
            if distribution_reward_values
            else None
        ),
        "avg_distribution_xp": (
            (sum(float(v) for v in distribution_xp_values) / len(distribution_xp_values))
            if distribution_xp_values
            else None
        ),
        "latest_distribution_xp": (
            float(distribution_xp_values[-1]) if distribution_xp_values else None
        ),
        "avg_distribution_xp_boost": (
            (sum(float(v) for v in distribution_xp_boost_values) / len(distribution_xp_boost_values))
            if distribution_xp_boost_values
            else None
        ),
        "latest_distribution_xp_boost": (
            float(distribution_xp_boost_values[-1]) if distribution_xp_boost_values else None
        ),
        "avg_distribution_xp_alpha": (
            (sum(float(v) for v in distribution_xp_alpha_values) / len(distribution_xp_alpha_values))
            if distribution_xp_alpha_values
            else None
        ),
        "latest_distribution_xp_alpha": (
            float(distribution_xp_alpha_values[-1]) if distribution_xp_alpha_values else None
        ),
        "avg_distribution_xp_decay": (
            (sum(float(v) for v in distribution_xp_decay_values) / len(distribution_xp_decay_values))
            if distribution_xp_decay_values
            else None
        ),
        "latest_distribution_xp_decay": (
            float(distribution_xp_decay_values[-1]) if distribution_xp_decay_values else None
        ),
        "avg_distribution_xp_alpha_gated": (
            (sum(float(v) for v in distribution_xp_alpha_gated_values) / len(distribution_xp_alpha_gated_values))
            if distribution_xp_alpha_gated_values
            else None
        ),
        "latest_distribution_xp_alpha_gated": (
            float(distribution_xp_alpha_gated_values[-1]) if distribution_xp_alpha_gated_values else None
        ),
        "avg_distribution_xp_decay_gated": (
            (sum(float(v) for v in distribution_xp_decay_gated_values) / len(distribution_xp_decay_gated_values))
            if distribution_xp_decay_gated_values
            else None
        ),
        "latest_distribution_xp_decay_gated": (
            float(distribution_xp_decay_gated_values[-1]) if distribution_xp_decay_gated_values else None
        ),
        "avg_distribution_xp_boost_gated": (
            (sum(float(v) for v in distribution_xp_boost_gated_values) / len(distribution_xp_boost_gated_values))
            if distribution_xp_boost_gated_values
            else None
        ),
        "latest_distribution_xp_boost_gated": (
            float(distribution_xp_boost_gated_values[-1]) if distribution_xp_boost_gated_values else None
        ),
        "avg_distribution_xp_alpha_regime": (
            (sum(float(v) for v in distribution_xp_alpha_regime_values) / len(distribution_xp_alpha_regime_values))
            if distribution_xp_alpha_regime_values
            else None
        ),
        "latest_distribution_xp_alpha_regime": (
            float(distribution_xp_alpha_regime_values[-1]) if distribution_xp_alpha_regime_values else None
        ),
        "avg_distribution_xp_decay_regime": (
            (sum(float(v) for v in distribution_xp_decay_regime_values) / len(distribution_xp_decay_regime_values))
            if distribution_xp_decay_regime_values
            else None
        ),
        "latest_distribution_xp_decay_regime": (
            float(distribution_xp_decay_regime_values[-1]) if distribution_xp_decay_regime_values else None
        ),
        "avg_distribution_xp_boost_regime": (
            (sum(float(v) for v in distribution_xp_boost_regime_values) / len(distribution_xp_boost_regime_values))
            if distribution_xp_boost_regime_values
            else None
        ),
        "latest_distribution_xp_boost_regime": (
            float(distribution_xp_boost_regime_values[-1]) if distribution_xp_boost_regime_values else None
        ),
        "avg_distribution_xp_adapted": (
            (sum(float(v) for v in distribution_xp_adapted_values) / len(distribution_xp_adapted_values))
            if distribution_xp_adapted_values
            else None
        ),
        "latest_distribution_xp_adapted": (
            float(distribution_xp_adapted_values[-1]) if distribution_xp_adapted_values else None
        ),
        "avg_score_after_distribution_xp": (
            (
                sum(float(v) for v in score_after_distribution_xp_values)
                / len(score_after_distribution_xp_values)
            )
            if score_after_distribution_xp_values
            else None
        ),
        "avg_score_after_distribution_xp_adapted": (
            (
                sum(float(v) for v in score_after_distribution_xp_adapted_values)
                / len(score_after_distribution_xp_adapted_values)
            )
            if score_after_distribution_xp_adapted_values
            else None
        ),
        "avg_score_after_xp_stability_gate": (
            (
                sum(float(v) for v in score_after_xp_stability_gate_values)
                / len(score_after_xp_stability_gate_values)
            )
            if score_after_xp_stability_gate_values
            else None
        ),
        "latest_score_after_xp_stability_gate": (
            float(score_after_xp_stability_gate_values[-1]) if score_after_xp_stability_gate_values else None
        ),
        "avg_score_after_xp_regime": (
            (
                sum(float(v) for v in score_after_xp_regime_values)
                / len(score_after_xp_regime_values)
            )
            if score_after_xp_regime_values
            else None
        ),
        "latest_score_after_xp_regime": (
            float(score_after_xp_regime_values[-1]) if score_after_xp_regime_values else None
        ),
        "avg_xp_stability_index": (
            (sum(float(v) for v in xp_stability_index_values) / len(xp_stability_index_values))
            if xp_stability_index_values
            else None
        ),
        "latest_xp_stability_index": (
            float(xp_stability_index_values[-1]) if xp_stability_index_values else None
        ),
        "xp_regime_count": dict(regime_counts),
        "latest_xp_regime": (
            next((str(r.get("fusion_xp_regime")) for r in reversed(rows) if str(r.get("fusion_xp_regime") or "")), "")
            if rows
            else ""
        ),
        "xp_boost_success_corr": corr_xp_boost,
    }


def summarize_meta_policy(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    vectors: List[List[float]] = []
    regimes: Dict[str, int] = defaultdict(int)
    stability_vals: List[float] = []
    success_vals: List[float] = []
    for r in records:
        vec = r.get("meta_policy_vector")
        if isinstance(vec, list) and vec:
            fv = [float(v) for v in vec if _safe_float(v) is not None]
            if fv:
                vectors.append(fv)
        rg = str(r.get("meta_policy_regime_tag") or r.get("fusion_xp_regime") or "").strip()
        if rg:
            regimes[rg] += 1
        s = _safe_float(r.get("fusion_global_stability"))
        y = r.get("success")
        if s is not None and y is not None:
            stability_vals.append(float(s))
            success_vals.append(1.0 if bool(y) else 0.0)

    if not vectors:
        return {
            "meta_policy_drift": None,
            "meta_policy_volatility": None,
            "regime_freq": {},
            "policy_centroid": [],
            "policy_principal_direction": [],
            "stability_corr": None,
            "vector_dim": 0,
        }

    dim = min(len(v) for v in vectors)
    trimmed = [v[:dim] for v in vectors]
    centroid = [sum(v[i] for v in trimmed) / len(trimmed) for i in range(dim)]
    step_norms: List[float] = []
    principal = [0.0 for _ in range(dim)]
    if len(trimmed) >= 2:
        for i in range(1, len(trimmed)):
            diff = [trimmed[i][j] - trimmed[i - 1][j] for j in range(dim)]
            for j, d in enumerate(diff):
                principal[j] += d
            step_norms.append(math.sqrt(sum(d * d for d in diff)))
    drift = (sum(step_norms) / len(step_norms)) if step_norms else 0.0
    if len(step_norms) >= 2:
        m = sum(step_norms) / len(step_norms)
        volatility = math.sqrt(sum((x - m) ** 2 for x in step_norms) / len(step_norms))
    else:
        volatility = 0.0

    stability_corr = None
    if len(stability_vals) >= 2:
        mx = sum(stability_vals) / len(stability_vals)
        my = sum(success_vals) / len(success_vals)
        dx = [x - mx for x in stability_vals]
        dy = [y - my for y in success_vals]
        denx = sum(v * v for v in dx) ** 0.5
        deny = sum(v * v for v in dy) ** 0.5
        if denx > EPSILON and deny > EPSILON:
            stability_corr = sum(a * b for a, b in zip(dx, dy)) / (denx * deny)

    total_regimes = sum(regimes.values())
    regime_freq = {
        k: (v / total_regimes) if total_regimes > 0 else 0.0
        for k, v in sorted(regimes.items())
    }
    principal_norm = math.sqrt(sum(x * x for x in principal))
    if principal_norm > EPSILON:
        principal = [x / principal_norm for x in principal]

    return {
        "meta_policy_drift": drift,
        "meta_policy_volatility": volatility,
        "regime_freq": regime_freq,
        "policy_centroid": centroid,
        "policy_principal_direction": principal,
        "stability_corr": stability_corr,
        "vector_dim": dim,
    }


def summarize_meta_policy_drift(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    drift_avg_values: List[float] = []
    drift_accel_values: List[float] = []
    drift_variance_values: List[float] = []
    stability_scores: List[float] = []
    regime_counts: Dict[str, int] = defaultdict(int)
    for r in records:
        d = r.get("meta_policy_drift") if isinstance(r.get("meta_policy_drift"), Mapping) else {}
        avg_d = _safe_float(d.get("avg_drift"))
        acc_d = _safe_float(d.get("drift_accel"))
        var_d = _safe_float(d.get("variance"))
        if avg_d is not None:
            drift_avg_values.append(float(avg_d))
        if acc_d is not None:
            drift_accel_values.append(float(acc_d))
        if var_d is not None:
            drift_variance_values.append(float(var_d))
        s = _safe_float(r.get("meta_policy_stability_score"))
        if s is not None:
            stability_scores.append(float(s))
        regime = str(r.get("meta_policy_regime") or "").strip()
        if regime:
            regime_counts[regime] += 1
    return {
        "avg_drift": (
            (sum(drift_avg_values) / len(drift_avg_values)) if drift_avg_values else None
        ),
        "avg_drift_accel": (
            (sum(drift_accel_values) / len(drift_accel_values)) if drift_accel_values else None
        ),
        "drift_volatility": (
            (sum(drift_variance_values) / len(drift_variance_values)) if drift_variance_values else None
        ),
        "stability_score_mean": (
            (sum(stability_scores) / len(stability_scores)) if stability_scores else None
        ),
        "regime_histogram": dict(regime_counts),
        "latest_regime": (
            next((str(r.get("meta_policy_regime")) for r in reversed(records) if str(r.get("meta_policy_regime") or "")), "")
            if records
            else ""
        ),
    }


def summarize_meta_policy_transitions(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    transition_points: List[Mapping[str, Any]] = []
    type_counts: Dict[str, int] = defaultdict(int)
    phase_counts: Dict[str, int] = defaultdict(int)
    transition_rates: List[float] = []
    transition_strengths: List[float] = []
    phase_seq: List[str] = []
    for r in records:
        tr = r.get("meta_policy_transitions") if isinstance(r.get("meta_policy_transitions"), Mapping) else {}
        points = tr.get("transition_points") if isinstance(tr.get("transition_points"), list) else []
        for p in points:
            if not isinstance(p, Mapping):
                continue
            transition_points.append(p)
            for reason in p.get("reasons", []) if isinstance(p.get("reasons"), list) else []:
                if isinstance(reason, Mapping):
                    key = str(reason.get("type") or "")
                    if key:
                        type_counts[key] += 1
        phase = str(r.get("meta_policy_phase") or "").strip()
        if phase:
            phase_counts[phase] += 1
            phase_seq.append(phase)
        ti = r.get("meta_policy_transition_intensity") if isinstance(r.get("meta_policy_transition_intensity"), Mapping) else {}
        rt = _safe_float(ti.get("transition_rate"))
        st = _safe_float(ti.get("avg_transition_strength"))
        if rt is not None:
            transition_rates.append(float(rt))
        if st is not None:
            transition_strengths.append(float(st))

    phase_transition_matrix: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    if len(phase_seq) >= 2:
        for i in range(1, len(phase_seq)):
            a = phase_seq[i - 1]
            b = phase_seq[i]
            phase_transition_matrix[a][b] += 1

    major = sorted(
        transition_points,
        key=lambda p: float(_safe_float(p.get("strength")) or 0.0),
        reverse=True,
    )[:5]

    return {
        "total_transition_points": len(transition_points),
        "transition_type_frequency": dict(type_counts),
        "latest_phase": (phase_seq[-1] if phase_seq else ""),
        "phase_histogram": dict(phase_counts),
        "phase_transition_matrix": {k: dict(v) for k, v in phase_transition_matrix.items()},
        "transition_rate_avg": (
            (sum(transition_rates) / len(transition_rates)) if transition_rates else None
        ),
        "avg_transition_strength": (
            (sum(transition_strengths) / len(transition_strengths)) if transition_strengths else None
        ),
        "major_transitions": major,
    }


def summarize_meta_policy_forecast(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    probs: List[float] = []
    horizons: List[float] = []
    scores: List[float] = []
    drivers: Dict[str, int] = defaultdict(int)
    type_counts: Dict[str, int] = defaultdict(int)
    success_pairs: List[tuple[float, float]] = []
    hit_pairs: List[tuple[float, float]] = []

    for r in records:
        p = _safe_float(r.get("meta_policy_forecast_next_transition_prob"))
        h = _safe_float(r.get("meta_policy_forecast_horizon"))
        s = _safe_float(r.get("meta_policy_global_forecast_score"))
        if p is not None:
            probs.append(float(p))
            if r.get("success") is not None:
                # Transition probability should align with non-success spikes.
                hit_pairs.append((float(p), 0.0 if bool(r.get("success")) else 1.0))
        if h is not None:
            horizons.append(float(h))
        if s is not None:
            scores.append(float(s))
            if r.get("success") is not None:
                success_pairs.append((float(s), 1.0 if bool(r.get("success")) else 0.0))
        driver = str(r.get("meta_policy_global_forecast_driver") or "").strip()
        if driver:
            drivers[driver] += 1
        typ = str(r.get("meta_policy_forecast_type") or "").strip()
        if typ:
            type_counts[typ] += 1

    corr = (
        pearson_corr([x for x, _ in success_pairs], [y for _, y in success_pairs])
        if len(success_pairs) >= 2
        else None
    )
    latest_prob = probs[-1] if probs else None
    latest_horizon = horizons[-1] if horizons else None
    latest_score = scores[-1] if scores else None

    return {
        "avg_transition_prob": (sum(probs) / len(probs)) if probs else None,
        "latest_transition_prob": latest_prob,
        "avg_horizon": (sum(horizons) / len(horizons)) if horizons else None,
        "latest_horizon": latest_horizon,
        "avg_global_forecast_score": (sum(scores) / len(scores)) if scores else None,
        "latest_global_forecast_score": latest_score,
        "forecast_type_distribution": dict(type_counts),
        "driver_distribution": dict(drivers),
        "hit_ratio": (
            sum(1.0 for p, y in hit_pairs if ((p >= 0.5 and y >= 0.5) or (p < 0.5 and y < 0.5)))
            / len(hit_pairs)
            if hit_pairs
            else None
        ),
        "correlation_with_success": corr,
    }


def summarize_meta_policy_influence(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    raw_vals: List[float] = []
    scale_vals: List[float] = []
    score_vals: List[float] = []
    after_vals: List[float] = []
    mini_vals: List[float] = []
    step_vals: List[float] = []
    mode_vals: List[float] = []
    success_pairs: List[tuple[float, float]] = []

    for r in records:
        rv = _safe_float(r.get("meta_policy_influence_raw"))
        sv = _safe_float(r.get("meta_policy_influence_scale"))
        iv = _safe_float(r.get("meta_policy_influence_score"))
        av = _safe_float(r.get("score_after_meta_policy_influence"))
        if rv is not None:
            raw_vals.append(float(rv))
        if sv is not None:
            scale_vals.append(float(sv))
        if iv is not None:
            score_vals.append(float(iv))
            if r.get("success") is not None:
                success_pairs.append((float(iv), 1.0 if bool(r.get("success")) else 0.0))
        if av is not None:
            after_vals.append(float(av))
        dist = r.get("meta_policy_influence_distribution")
        if isinstance(dist, Mapping):
            mv = _safe_float(dist.get("mini_policy_bias"))
            stv = _safe_float(dist.get("step_policy_bias"))
            mdv = _safe_float(dist.get("mode_bias"))
            if mv is not None:
                mini_vals.append(float(mv))
            if stv is not None:
                step_vals.append(float(stv))
            if mdv is not None:
                mode_vals.append(float(mdv))

    corr = (
        pearson_corr([x for x, _ in success_pairs], [y for _, y in success_pairs])
        if len(success_pairs) >= 2
        else None
    )
    return {
        "influence_avg": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "influence_latest": score_vals[-1] if score_vals else None,
        "influence_raw_avg": (sum(raw_vals) / len(raw_vals)) if raw_vals else None,
        "influence_scale_avg": (sum(scale_vals) / len(scale_vals)) if scale_vals else None,
        "influence_corr": corr,
        "score_after_influence_avg": (sum(after_vals) / len(after_vals)) if after_vals else None,
        "distribution_avg": {
            "mini_policy_bias": (sum(mini_vals) / len(mini_vals)) if mini_vals else None,
            "step_policy_bias": (sum(step_vals) / len(step_vals)) if step_vals else None,
            "mode_bias": (sum(mode_vals) / len(mode_vals)) if mode_vals else None,
        },
    }


def summarize_meta_policy_cross_influence(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    raw_vals: List[float] = []
    gated_vals: List[float] = []
    alpha_vals: List[float] = []
    decay_vals: List[float] = []
    boost_vals: List[float] = []
    score_vals: List[float] = []
    corr_pairs: List[tuple[float, float]] = []

    for r in records:
        rv = _safe_float(r.get("meta_policy_cross_xp_influence_raw"))
        gv = _safe_float(r.get("meta_policy_cross_xp_influence_gated"))
        av = _safe_float(r.get("xp_alpha_after_meta_policy"))
        dv = _safe_float(r.get("xp_decay_after_meta_policy"))
        bv = _safe_float(r.get("xp_boost_after_meta_policy"))
        sv = _safe_float(r.get("score_after_meta_policy_cross_xp"))
        if rv is not None:
            raw_vals.append(float(rv))
        if gv is not None:
            gated_vals.append(float(gv))
            if r.get("success") is not None:
                corr_pairs.append((float(gv), 1.0 if bool(r.get("success")) else 0.0))
        if av is not None:
            alpha_vals.append(float(av))
        if dv is not None:
            decay_vals.append(float(dv))
        if bv is not None:
            boost_vals.append(float(bv))
        if sv is not None:
            score_vals.append(float(sv))

    corr = (
        pearson_corr([x for x, _ in corr_pairs], [y for _, y in corr_pairs])
        if len(corr_pairs) >= 2
        else None
    )
    return {
        "raw_avg": (sum(raw_vals) / len(raw_vals)) if raw_vals else None,
        "gated_avg": (sum(gated_vals) / len(gated_vals)) if gated_vals else None,
        "gated_latest": (gated_vals[-1] if gated_vals else None),
        "xp_alpha_avg": (sum(alpha_vals) / len(alpha_vals)) if alpha_vals else None,
        "xp_decay_avg": (sum(decay_vals) / len(decay_vals)) if decay_vals else None,
        "xp_boost_avg": (sum(boost_vals) / len(boost_vals)) if boost_vals else None,
        "score_after_cross_avg": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "cross_success_corr": corr,
    }


def summarize_meta_policy_mode_influence(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    bias_vals: List[float] = []
    bias_v09_vals: List[float] = []
    coherence_bias_vals: List[float] = []
    self_audit_bias_vals: List[float] = []
    score_vals: List[float] = []
    score_v09_vals: List[float] = []
    mode_counts: Dict[str, int] = defaultdict(int)
    mode_v09_counts: Dict[str, int] = defaultdict(int)
    coherence_states: Dict[str, int] = defaultdict(int)
    self_audit_states: Dict[str, int] = defaultdict(int)
    corr_pairs: List[tuple[float, float]] = []
    corr_v09_pairs: List[tuple[float, float]] = []

    for r in records:
        b = _safe_float(r.get("meta_policy_mode_bias"))
        b9 = _safe_float(r.get("meta_policy_mode_bias_v0_9"))
        bc = _safe_float(r.get("meta_policy_mode_bias_coherence"))
        ba = _safe_float(r.get("meta_policy_mode_bias_self_audit"))
        s = _safe_float(r.get("score_after_meta_policy_mode"))
        s9 = _safe_float(r.get("score_after_meta_policy_v0_9"))
        m = str(r.get("mode_after_meta_policy") or "").strip()
        m9 = str(r.get("mode_after_meta_policy_v0_9") or "").strip()
        cs = str(r.get("meta_policy_coherence_state") or "").strip()
        as_ = str(r.get("meta_policy_self_audit_state") or "").strip()
        if b is not None:
            bias_vals.append(float(b))
            if r.get("success") is not None:
                corr_pairs.append((float(b), 1.0 if bool(r.get("success")) else 0.0))
        if b9 is not None:
            bias_v09_vals.append(float(b9))
            if r.get("success") is not None:
                corr_v09_pairs.append((float(b9), 1.0 if bool(r.get("success")) else 0.0))
        if bc is not None:
            coherence_bias_vals.append(float(bc))
        if ba is not None:
            self_audit_bias_vals.append(float(ba))
        if s is not None:
            score_vals.append(float(s))
        if s9 is not None:
            score_v09_vals.append(float(s9))
        if m:
            mode_counts[m] += 1
        if m9:
            mode_v09_counts[m9] += 1
        if cs:
            coherence_states[cs] += 1
        if as_:
            self_audit_states[as_] += 1

    corr = (
        pearson_corr([x for x, _ in corr_pairs], [y for _, y in corr_pairs])
        if len(corr_pairs) >= 2
        else None
    )
    corr_v09 = (
        pearson_corr([x for x, _ in corr_v09_pairs], [y for _, y in corr_v09_pairs])
        if len(corr_v09_pairs) >= 2
        else None
    )
    return {
        "mode_bias_avg": (sum(bias_vals) / len(bias_vals)) if bias_vals else None,
        "mode_bias_latest": (bias_vals[-1] if bias_vals else None),
        "mode_bias_v0_9_avg": (sum(bias_v09_vals) / len(bias_v09_vals)) if bias_v09_vals else None,
        "mode_bias_v0_9_latest": (bias_v09_vals[-1] if bias_v09_vals else None),
        "mode_bias_coherence_avg": (
            (sum(coherence_bias_vals) / len(coherence_bias_vals))
            if coherence_bias_vals
            else None
        ),
        "mode_bias_self_audit_avg": (
            (sum(self_audit_bias_vals) / len(self_audit_bias_vals))
            if self_audit_bias_vals
            else None
        ),
        "score_after_mode_avg": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "score_after_mode_v0_9_avg": (
            (sum(score_v09_vals) / len(score_v09_vals)) if score_v09_vals else None
        ),
        "mode_switch_histogram": dict(mode_counts),
        "mode_switch_histogram_v0_9": dict(mode_v09_counts),
        "coherence_state_histogram": dict(coherence_states),
        "self_audit_state_histogram": dict(self_audit_states),
        "mode_bias_success_corr": corr,
        "mode_bias_v0_9_success_corr": corr_v09,
    }


def summarize_meta_policy_coherence(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    coherence_vals: List[float] = []
    influence_vals: List[float] = []
    score_vals: List[float] = []
    state_counts: Dict[str, int] = defaultdict(int)
    audit_counts: Dict[str, int] = defaultdict(int)
    corr_pairs: List[tuple[float, float]] = []

    for r in records:
        c = _safe_float(r.get("meta_policy_coherence_score"))
        i = _safe_float(r.get("meta_policy_coherence_influence"))
        s = _safe_float(r.get("score_after_meta_policy_coherence"))
        st = str(r.get("meta_policy_coherence_state") or "").strip()
        au = str(r.get("meta_policy_self_audit_state") or "").strip()
        if c is not None:
            coherence_vals.append(float(c))
            if r.get("success") is not None:
                corr_pairs.append((float(c), 1.0 if bool(r.get("success")) else 0.0))
        if i is not None:
            influence_vals.append(float(i))
        if s is not None:
            score_vals.append(float(s))
        if st:
            state_counts[st] += 1
        if au:
            audit_counts[au] += 1

    corr = (
        pearson_corr([x for x, _ in corr_pairs], [y for _, y in corr_pairs])
        if len(corr_pairs) >= 2
        else None
    )
    return {
        "coherence_avg": (sum(coherence_vals) / len(coherence_vals)) if coherence_vals else None,
        "coherence_latest": (coherence_vals[-1] if coherence_vals else None),
        "coherence_influence_avg": (
            (sum(influence_vals) / len(influence_vals)) if influence_vals else None
        ),
        "coherence_influence_latest": (influence_vals[-1] if influence_vals else None),
        "score_after_coherence_avg": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "score_after_coherence_latest": (score_vals[-1] if score_vals else None),
        "coherence_state_histogram": dict(state_counts),
        "self_audit_state_histogram": dict(audit_counts),
        "coherence_success_corr": corr,
    }


def summarize_meta_policy_optimizer(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    loss_vals: List[float] = []
    update_norm_vals: List[float] = []
    param_norm_vals: List[float] = []
    score_vals: List[float] = []
    corr_pairs: List[tuple[float, float]] = []

    for r in records:
        loss = _safe_float(r.get("meta_policy_optimizer_loss"))
        upd = _safe_float(r.get("meta_policy_optimizer_update_norm"))
        prm = _safe_float(r.get("meta_policy_optimizer_param_norm"))
        sc = _safe_float(r.get("score_after_meta_policy_optimizer"))
        if loss is not None:
            loss_vals.append(float(loss))
            if r.get("success") is not None:
                corr_pairs.append((float(loss), 1.0 if bool(r.get("success")) else 0.0))
        if upd is not None:
            update_norm_vals.append(float(upd))
        if prm is not None:
            param_norm_vals.append(float(prm))
        if sc is not None:
            score_vals.append(float(sc))

    corr = (
        pearson_corr([x for x, _ in corr_pairs], [y for _, y in corr_pairs])
        if len(corr_pairs) >= 2
        else None
    )
    return {
        "avg_loss": (sum(loss_vals) / len(loss_vals)) if loss_vals else None,
        "latest_loss": (loss_vals[-1] if loss_vals else None),
        "avg_update_norm": (sum(update_norm_vals) / len(update_norm_vals)) if update_norm_vals else None,
        "latest_update_norm": (update_norm_vals[-1] if update_norm_vals else None),
        "avg_param_norm": (sum(param_norm_vals) / len(param_norm_vals)) if param_norm_vals else None,
        "latest_param_norm": (param_norm_vals[-1] if param_norm_vals else None),
        "avg_score_after_optimizer": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "latest_score_after_optimizer": (score_vals[-1] if score_vals else None),
        "loss_success_corr": corr,
    }


def summarize_optimizer_stability(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    grad_vals: List[float] = []
    update_vals: List[float] = []
    param_vals: List[float] = []
    lr_vals: List[float] = []
    corr_vals: List[float] = []
    score_vals: List[float] = []
    state_hist: Counter[str] = Counter()

    for r in records:
        v = _safe_float(r.get("smoothed_grad_norm"))
        if v is not None:
            grad_vals.append(float(v))
        v = _safe_float(r.get("smoothed_update_norm"))
        if v is not None:
            update_vals.append(float(v))
        v = _safe_float(r.get("smoothed_param_norm"))
        if v is not None:
            param_vals.append(float(v))
        v = _safe_float(r.get("effective_lr"))
        if v is not None:
            lr_vals.append(float(v))
        v = _safe_float(r.get("coherence_correction_mag"))
        if v is not None:
            corr_vals.append(float(v))
        v = _safe_float(r.get("score_after_optimizer_v1_1"))
        if v is not None:
            score_vals.append(float(v))
        st = str(r.get("optimizer_stability_state") or "").strip()
        if st:
            state_hist[st] += 1

    return {
        "avg_smoothed_grad_norm": (sum(grad_vals) / len(grad_vals)) if grad_vals else None,
        "latest_smoothed_grad_norm": (grad_vals[-1] if grad_vals else None),
        "avg_smoothed_update_norm": (sum(update_vals) / len(update_vals)) if update_vals else None,
        "latest_smoothed_update_norm": (update_vals[-1] if update_vals else None),
        "avg_smoothed_param_norm": (sum(param_vals) / len(param_vals)) if param_vals else None,
        "latest_smoothed_param_norm": (param_vals[-1] if param_vals else None),
        "avg_effective_lr": (sum(lr_vals) / len(lr_vals)) if lr_vals else None,
        "latest_effective_lr": (lr_vals[-1] if lr_vals else None),
        "avg_coherence_correction_mag": (sum(corr_vals) / len(corr_vals)) if corr_vals else None,
        "latest_coherence_correction_mag": (corr_vals[-1] if corr_vals else None),
        "avg_score_after_optimizer_v1_1": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "latest_score_after_optimizer_v1_1": (score_vals[-1] if score_vals else None),
        "optimizer_stability_state_histogram": dict(state_hist),
    }


def summarize_optimizer_coupling(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    mode_hist: Counter[str] = Counter()
    bias_vals: List[float] = []
    effect_vals: List[float] = []
    score_vals: List[float] = []
    feedback_vals: List[float] = []
    pairs: List[tuple[float, float]] = []
    for r in records:
        mode = str(r.get("optimizer_mode_v1_2") or "").strip()
        if mode:
            mode_hist[mode] += 1
        v = _safe_float(r.get("optimizer_direction_bias_v1_2"))
        if v is not None:
            bias_vals.append(float(v))
        v = _safe_float(r.get("optimizer_coupling_effect_v1_2"))
        if v is not None:
            effect_vals.append(float(v))
            if r.get("success") is not None:
                pairs.append((float(v), 1.0 if bool(r.get("success")) else 0.0))
        v = _safe_float(r.get("score_after_optimizer_v1_2"))
        if v is not None:
            score_vals.append(float(v))
        v = _safe_float(r.get("meta_policy_stability_feedback_v1_2"))
        if v is not None:
            feedback_vals.append(float(v))

    corr = (
        pearson_corr([x for x, _ in pairs], [y for _, y in pairs])
        if len(pairs) >= 2
        else None
    )
    return {
        "mode_histogram_v1_2": dict(mode_hist),
        "avg_direction_bias_v1_2": (sum(bias_vals) / len(bias_vals)) if bias_vals else None,
        "latest_direction_bias_v1_2": (bias_vals[-1] if bias_vals else None),
        "avg_coupling_effect_v1_2": (sum(effect_vals) / len(effect_vals)) if effect_vals else None,
        "latest_coupling_effect_v1_2": (effect_vals[-1] if effect_vals else None),
        "avg_score_after_optimizer_v1_2": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "latest_score_after_optimizer_v1_2": (score_vals[-1] if score_vals else None),
        "avg_meta_policy_stability_feedback_v1_2": (
            (sum(feedback_vals) / len(feedback_vals)) if feedback_vals else None
        ),
        "latest_meta_policy_stability_feedback_v1_2": (
            feedback_vals[-1] if feedback_vals else None
        ),
        "coupling_success_corr_v1_2": corr,
    }


def summarize_meta_policy_convergence(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    idx_vals: List[float] = []
    corr_vals: List[float] = []
    score_vals: List[float] = []
    cls_hist: Counter[str] = Counter()
    pairs: List[tuple[float, float]] = []
    for r in records:
        v = _safe_float(r.get("meta_policy_convergence_index"))
        if v is not None:
            idx_vals.append(float(v))
            if r.get("success") is not None:
                pairs.append((float(v), 1.0 if bool(r.get("success")) else 0.0))
        v = _safe_float(r.get("optimizer_convergence_correction"))
        if v is not None:
            corr_vals.append(float(v))
        v = _safe_float(r.get("score_after_optimizer_v1_3"))
        if v is not None:
            score_vals.append(float(v))
        c = str(r.get("meta_policy_convergence_class") or "").strip()
        if c:
            cls_hist[c] += 1

    corr = (
        pearson_corr([x for x, _ in pairs], [y for _, y in pairs])
        if len(pairs) >= 2
        else None
    )
    return {
        "avg_meta_policy_convergence_index": (sum(idx_vals) / len(idx_vals)) if idx_vals else None,
        "latest_meta_policy_convergence_index": (idx_vals[-1] if idx_vals else None),
        "avg_optimizer_convergence_correction": (sum(corr_vals) / len(corr_vals)) if corr_vals else None,
        "latest_optimizer_convergence_correction": (corr_vals[-1] if corr_vals else None),
        "avg_score_after_optimizer_v1_3": (sum(score_vals) / len(score_vals)) if score_vals else None,
        "latest_score_after_optimizer_v1_3": (score_vals[-1] if score_vals else None),
        "meta_policy_convergence_class_histogram": dict(cls_hist),
        "convergence_success_corr": corr,
    }


def summarize_evolution_trigger_learning(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    reward_vals: List[float] = []
    xp_vals: List[float] = []
    raw_vals: List[float] = []
    adj_vals: List[float] = []
    final_vals: List[float] = []
    score_vals: List[float] = []
    success_pairs: List[tuple[float, float]] = []
    for r in records:
        rv = _safe_float(r.get("evolution_reward"))
        xv = _safe_float(r.get("evolution_trigger_xp"))
        raw = _safe_float(r.get("evolution_trigger_raw"))
        adj = _safe_float(r.get("evolution_trigger_adjustment"))
        fv = _safe_float(r.get("evolution_trigger_final"))
        sv = _safe_float(r.get("score_after_evolution_trigger_learning"))
        if rv is not None:
            reward_vals.append(float(rv))
        if xv is not None:
            xp_vals.append(float(xv))
        if raw is not None:
            raw_vals.append(float(raw))
        if adj is not None:
            adj_vals.append(float(adj))
        if fv is not None:
            final_vals.append(float(fv))
            if r.get("success") is not None:
                success_pairs.append((float(fv), 1.0 if bool(r.get("success")) else 0.0))
        if sv is not None:
            score_vals.append(float(sv))

    corr = (
        pearson_corr([x for x, _ in success_pairs], [y for _, y in success_pairs])
        if len(success_pairs) >= 2
        else None
    )
    return {
        "avg_evolution_reward": (sum(reward_vals) / len(reward_vals)) if reward_vals else None,
        "latest_evolution_reward": (reward_vals[-1] if reward_vals else None),
        "avg_evolution_trigger_xp": (sum(xp_vals) / len(xp_vals)) if xp_vals else None,
        "latest_evolution_trigger_xp": (xp_vals[-1] if xp_vals else None),
        "avg_evolution_trigger_raw": (sum(raw_vals) / len(raw_vals)) if raw_vals else None,
        "latest_evolution_trigger_raw": (raw_vals[-1] if raw_vals else None),
        "avg_evolution_trigger_adjustment": (sum(adj_vals) / len(adj_vals)) if adj_vals else None,
        "latest_evolution_trigger_adjustment": (adj_vals[-1] if adj_vals else None),
        "avg_evolution_trigger_final": (sum(final_vals) / len(final_vals)) if final_vals else None,
        "latest_evolution_trigger_final": (final_vals[-1] if final_vals else None),
        "avg_score_after_evolution_trigger_learning": (
            (sum(score_vals) / len(score_vals)) if score_vals else None
        ),
        "latest_score_after_evolution_trigger_learning": (score_vals[-1] if score_vals else None),
        "evolution_trigger_success_corr": corr,
    }


def summarize_fusion_drift(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    fusion_rows = [r for r in records if _safe_float(r.get("fusion_prior_used")) is not None]
    if not fusion_rows:
        return {
            "fusion_mode_entropy": None,
            "fusion_cause_shift": None,
            "fusion_success_corr_delta": None,
            "needs_rebalance": False,
        }

    mode_counts: Dict[str, int] = defaultdict(int)
    cause_counts: Dict[str, int] = defaultdict(int)
    for r in fusion_rows:
        mode = str(r.get("fusion_mode_used") or r.get("mode") or "unknown")
        cause = str(r.get("fusion_cause_used") or r.get("router_dominant_cause") or "unknown")
        mode_counts[mode] += 1
        cause_counts[cause] += 1

    total = float(sum(mode_counts.values()))
    mode_entropy = None
    if total > 0:
        probs = [c / total for c in mode_counts.values() if c > 0]
        raw_entropy = -sum(p * math.log(p + EPSILON) for p in probs)
        max_entropy = math.log(max(1, len(mode_counts)))
        mode_entropy = (raw_entropy / max_entropy) if max_entropy > EPSILON else 0.0

    midpoint = max(1, len(fusion_rows) // 2)
    left = fusion_rows[:midpoint]
    right = fusion_rows[midpoint:]

    def _dist(rows: List[Dict[str, Any]]) -> Dict[str, float]:
        d: Dict[str, float] = defaultdict(float)
        n = float(len(rows))
        if n <= 0:
            return d
        for row in rows:
            k = str(row.get("fusion_cause_used") or row.get("router_dominant_cause") or "unknown")
            d[k] += 1.0 / n
        return d

    left_d = _dist(left)
    right_d = _dist(right)
    all_keys = set(left_d.keys()) | set(right_d.keys())
    cause_shift = 0.0
    if all_keys:
        cause_shift = 0.5 * sum(abs(left_d.get(k, 0.0) - right_d.get(k, 0.0)) for k in all_keys)

    def _corr(rows: List[Dict[str, Any]]) -> Optional[float]:
        pairs = []
        for row in rows:
            fp = _safe_float(row.get("fusion_prior_used"))
            if fp is None or row.get("success") is None:
                continue
            pairs.append((fp, 1.0 if bool(row.get("success")) else 0.0))
        if len(pairs) < 2:
            return None
        return pearson_corr([x for x, _ in pairs], [y for _, y in pairs])

    corr_left = _corr(left)
    corr_right = _corr(right)
    corr_delta = None
    if corr_left is not None and corr_right is not None:
        corr_delta = corr_right - corr_left

    needs_rebalance = False
    if mode_entropy is not None and mode_entropy < 0.40:
        needs_rebalance = True
    if cause_shift > 0.35:
        needs_rebalance = True
    if corr_delta is not None and corr_delta < -0.15:
        needs_rebalance = True

    return {
        "fusion_mode_entropy": mode_entropy,
        "fusion_cause_shift": cause_shift,
        "fusion_success_corr_delta": corr_delta,
        "needs_rebalance": needs_rebalance,
    }


def recommended_weights(summary_by_mode: Mapping[str, Mapping[str, Any]]) -> Dict[str, Dict[str, float]]:
    """Estimate per-mode recommended weights from correlations."""
    rec: Dict[str, Dict[str, float]] = {}
    for mode, item in summary_by_mode.items():
        corr = item.get("correlations", {})
        c_sigma = corr.get("success_vs_avg_sigma")
        c_law = corr.get("success_vs_law_score")
        c_cost = corr.get("success_vs_cost")

        raw_sigma = max(0.0, float(c_sigma)) if c_sigma is not None else 0.0
        raw_law = max(0.0, float(c_law)) if c_law is not None else 0.0
        raw_cost = max(0.0, -float(c_cost)) if c_cost is not None else 0.0

        total = raw_cost + raw_sigma + raw_law
        if total <= EPSILON:
            rec[mode] = {"cost": 0.5, "sigma": 0.3, "law": 0.2}
            continue
        rec[mode] = {
            "cost": raw_cost / total,
            "sigma": raw_sigma / total,
            "law": raw_law / total,
        }
    return rec


def render_report(
    summary_by_mode: Mapping[str, Mapping[str, Any]],
    recommendations: Mapping[str, Mapping[str, float]],
) -> str:
    lines: List[str] = []
    lines.append("=== StructureOS Weight Correlation Report ===")
    lines.append("")
    for mode in sorted(summary_by_mode.keys()):
        row = summary_by_mode[mode]
        corr = row.get("correlations", {})
        failure = row.get("failure_metrics", {})
        lines.append(f"[Mode: {mode}]")
        lines.append(f"samples: {row.get('samples', 0)}")
        lines.append(f"success_rate: {_fmt(row.get('success_rate'))}")
        lines.append(f"fail_rate: {_fmt(row.get('fail_rate'))}")
        lines.append(f"avg_sigma: {_fmt(row.get('avg_sigma'))}")
        lines.append(f"avg_law_score: {_fmt(row.get('avg_law_score'))}")
        lines.append(f"avg_cost: {_fmt(row.get('avg_cost'))}")
        lines.append(f"avg_drift_after: {_fmt(row.get('avg_drift_after'))}")
        lines.append(f"sigma_drift_ratio: {_fmt(row.get('sigma_drift_ratio'))}")
        lines.append(f"law_efficiency: {_fmt(row.get('law_efficiency'))}")
        lines.append(f"structure_robustness: {_fmt(row.get('structure_robustness'))}")
        lines.append("")
        lines.append(f"Failure.avg_law_reject_count: {_fmt(failure.get('avg_law_reject_count'))}")
        lines.append(f"Failure.avg_sigma_drop: {_fmt(failure.get('avg_sigma_drop'))}")
        lines.append(f"Failure.avg_cost_spike: {_fmt(failure.get('avg_cost_spike'))}")
        lines.append(f"Failure.avg_mini_bias_ratio: {_fmt(failure.get('avg_mini_bias_ratio'))}")
        lines.append(
            f"Failure.avg_structure_mismatch_count: {_fmt(failure.get('avg_structure_mismatch_count'))}"
        )
        lines.append(f"Failure.dominant_failure_cause: {failure.get('dominant_failure_cause', 'none')}")
        lines.append("")
        lines.append(f"Correlation(success_rate, avg_sigma): {_fmt(corr.get('success_vs_avg_sigma'))}")
        lines.append(f"Correlation(success_rate, law_score): {_fmt(corr.get('success_vs_law_score'))}")
        lines.append(f"Correlation(success_rate, cost): {_fmt(corr.get('success_vs_cost'))}")
        lines.append(f"Correlation(law_score, avg_sigma): {_fmt(corr.get('law_score_vs_avg_sigma'))}")
        lines.append(f"Correlation(drift_after, avg_sigma): {_fmt(corr.get('drift_after_vs_avg_sigma'))}")
        lines.append(
            f"Correlation(fail_rate, law_reject_count): {_fmt(corr.get('fail_rate_vs_law_reject_count'))}"
        )
        lines.append(
            f"Correlation(fail_rate, sigma_drop_avg): {_fmt(corr.get('fail_rate_vs_sigma_drop_avg'))}"
        )
        lines.append(
            f"Correlation(fail_rate, cost_spike_avg): {_fmt(corr.get('fail_rate_vs_cost_spike_avg'))}"
        )
        lines.append(
            f"Correlation(fail_rate, mini_bias_ratio): {_fmt(corr.get('fail_rate_vs_mini_bias_ratio'))}"
        )
        lines.append(
            f"Correlation(fail_rate, structure_mismatch_count): {_fmt(corr.get('fail_rate_vs_structure_mismatch_count'))}"
        )
        lines.append("")
        lines.append(f"Recommended Weights ({mode}):")
        lines.append(json.dumps(recommendations.get(mode, {}), ensure_ascii=False, indent=2))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    try:
        return f"{float(value):.4f}"
    except (TypeError, ValueError):
        return str(value)


def collect_records(paths: Sequence[Path]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for path in paths:
        rows.extend(load_records_from_path(path))
    return rows


def resolve_inputs(explicit_inputs: Sequence[str], scan_roots: Sequence[str]) -> List[Path]:
    files: List[Path] = []
    for item in explicit_inputs:
        p = Path(item)
        if p.is_file():
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.rglob("*.jsonl")))
            files.extend(sorted(p.rglob("*.json")))
    for root in scan_roots:
        rp = Path(root)
        if not rp.exists():
            continue
        files.extend(sorted(rp.rglob("*.jsonl")))
        files.extend(sorted(rp.rglob("*.json")))
    # 重複排除
    uniq = list(dict.fromkeys(files))
    return uniq


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze StructureOS strategy metrics and recommend weights.")
    parser.add_argument(
        "--input",
        action="append",
        default=[],
        help="Input file or directory. Can be specified multiple times.",
    )
    parser.add_argument(
        "--scan-root",
        action="append",
        default=[],
        help="Scan root recursively for *.json/*.jsonl.",
    )
    parser.add_argument(
        "--out-json",
        default="no_stall/reports/structure_weight_correlation.json",
    )
    parser.add_argument(
        "--out-text",
        default="no_stall/reports/structure_weight_correlation.txt",
    )
    args = parser.parse_args()

    default_inputs = [
        "nostall_os/state/learning_state.json",
        "logs/pipeline_metrics.jsonl",
        "nostall_os/parallel_logs",
    ]
    explicit = args.input if args.input else default_inputs
    files = resolve_inputs(explicit_inputs=explicit, scan_roots=args.scan_root)
    rows = collect_records(files)
    step_rows = collect_step_learning_records(files)
    sequence_rows = collect_step_sequence_records(files)
    interaction_rows = collect_step_interaction_records(files)
    summary = summarize_by_mode(rows)
    step_summary = summarize_step_learning_by_mode(step_rows)
    step_router_correlation = summarize_step_router_correlation(step_rows)
    patch_strategy_correlation = summarize_patch_strategy_correlation(step_rows)
    patch_strategy_xp = summarize_patch_strategy_xp(step_rows)
    lambda_seq_summary = summarize_lambda_seq(step_rows)
    beta_seq_summary = summarize_beta_seq(step_rows)
    beta_seq_meta_summary = summarize_beta_seq_meta(step_rows)
    beta_seq_hyper_summary = summarize_beta_seq_hyper_meta(step_rows)
    interaction_gamma_summary = summarize_interaction_gamma_xp(step_rows)
    interaction_gamma_hyper_summary = summarize_interaction_gamma_hyper(step_rows)
    interaction_gamma_reward_summary = summarize_interaction_gamma_reward(step_rows)
    interaction_gamma_reward_hyper_summary = summarize_interaction_gamma_reward_hyper(step_rows)
    fusion_summary = summarize_multi_condition_fusion(step_rows)
    fusion_drift = summarize_fusion_drift(step_rows)
    fusion_cluster_summary = summarize_fusion_clusters(step_rows)
    fusion_transition_summary = summarize_fusion_transitions(step_rows)
    fusion_stability = summarize_fusion_stability(step_rows)
    fusion_stable_patterns = summarize_fusion_stable_patterns(step_rows)
    meta_policy_summary = summarize_meta_policy(step_rows)
    meta_policy_drift_summary = summarize_meta_policy_drift(step_rows)
    meta_policy_transition_summary = summarize_meta_policy_transitions(step_rows)
    meta_policy_forecast_summary = summarize_meta_policy_forecast(step_rows)
    meta_policy_influence_summary = summarize_meta_policy_influence(step_rows)
    meta_policy_cross_influence_summary = summarize_meta_policy_cross_influence(step_rows)
    meta_policy_mode_influence_summary = summarize_meta_policy_mode_influence(step_rows)
    meta_policy_coherence_summary = summarize_meta_policy_coherence(step_rows)
    meta_policy_optimizer_summary = summarize_meta_policy_optimizer(step_rows)
    optimizer_stability_summary = summarize_optimizer_stability(step_rows)
    optimizer_coupling_summary = summarize_optimizer_coupling(step_rows)
    meta_policy_convergence_summary = summarize_meta_policy_convergence(step_rows)
    evolution_trigger_learning_summary = summarize_evolution_trigger_learning(step_rows)
    step_sequence_patterns = summarize_step_sequence_patterns(sequence_rows)
    step_interaction_patterns = summarize_step_interaction_patterns(interaction_rows)
    recommendations = recommended_weights(summary)
    report_text = render_report(summary, recommendations)

    payload = {
        "input_files": [str(p) for p in files],
        "record_count": len(rows),
        "summary_by_mode": summary,
        "step_learning_by_mode": step_summary,
        "step_router_correlation": step_router_correlation,
        "patch_strategy_correlation": patch_strategy_correlation,
        "patch_strategy_xp": patch_strategy_xp,
        "lambda_seq_summary": lambda_seq_summary,
        "lambda_seq_xp_by_mode": lambda_seq_summary.get("by_mode_avg", {}),
        "lambda_seq_xp_by_cause": lambda_seq_summary.get("by_cause_avg", {}),
        "lambda_seq_xp_timeline": lambda_seq_summary.get("timeline", []),
        "lambda_seq_xp_correlation": lambda_seq_summary.get("success_corr"),
        "beta_seq_xp_by_mode": beta_seq_summary.get("by_mode_avg", {}),
        "beta_seq_xp_by_cause": beta_seq_summary.get("by_cause_avg", {}),
        "beta_seq_xp_timeline": beta_seq_summary.get("timeline", []),
        "beta_seq_correlation": beta_seq_summary.get("success_corr"),
        "beta_seq_meta_by_mode": beta_seq_meta_summary.get("by_mode", {}),
        "beta_seq_meta_by_cause": beta_seq_meta_summary.get("by_cause", {}),
        "beta_seq_meta_correlation": beta_seq_meta_summary.get("correlation"),
        "beta_seq_hyper_by_mode": beta_seq_hyper_summary.get("by_mode", {}),
        "beta_seq_hyper_by_cause": beta_seq_hyper_summary.get("by_cause", {}),
        "beta_seq_hyper_alpha_corr": beta_seq_hyper_summary.get("alpha_success_corr"),
        "beta_seq_hyper_decay_corr": beta_seq_hyper_summary.get("decay_success_corr"),
        "interaction_gamma_by_mode": interaction_gamma_summary.get("by_mode", {}),
        "interaction_gamma_by_cause": interaction_gamma_summary.get("by_cause", {}),
        "interaction_gamma_timeline": interaction_gamma_summary.get("timeline", []),
        "interaction_gamma_vs_success_correlation": interaction_gamma_summary.get("success_corr"),
        "gamma_hyper_by_mode": interaction_gamma_hyper_summary.get("by_mode", {}),
        "gamma_hyper_by_cause": interaction_gamma_hyper_summary.get("by_cause", {}),
        "gamma_hyper_timeline": interaction_gamma_hyper_summary.get("timeline", []),
        "gamma_hyper_correlation": {
            "alpha_success_corr": interaction_gamma_hyper_summary.get("alpha_success_corr"),
            "decay_success_corr": interaction_gamma_hyper_summary.get("decay_success_corr"),
        },
        "gamma_reward_by_mode": interaction_gamma_reward_summary.get("by_mode", {}),
        "gamma_reward_by_cause": interaction_gamma_reward_summary.get("by_cause", {}),
        "gamma_reward_timeline": interaction_gamma_reward_summary.get("timeline", []),
        "gamma_reward_correlation": interaction_gamma_reward_summary.get("success_corr"),
        "reward_hyper_by_mode": interaction_gamma_reward_hyper_summary.get("by_mode", {}),
        "reward_hyper_by_cause": interaction_gamma_reward_hyper_summary.get("by_cause", {}),
        "reward_hyper_timeline": interaction_gamma_reward_hyper_summary.get("timeline", []),
        "reward_hyper_correlation": interaction_gamma_reward_hyper_summary.get("success_corr"),
        "fusion_by_mode": fusion_summary.get("fusion_by_mode", {}),
        "fusion_by_cause": fusion_summary.get("fusion_by_cause", {}),
        "fusion_timeline": fusion_summary.get("fusion_timeline", []),
        "fusion_top_combinations": fusion_summary.get("fusion_top_combinations", []),
        "fusion_success_correlation": fusion_summary.get("fusion_success_corr"),
        "fusion_transition_influence": fusion_summary.get("fusion_transition_influence"),
        "fusion_drift": fusion_drift,
        "fusion_cluster_summary": fusion_cluster_summary,
        "fusion_transition_summary": fusion_transition_summary,
        "fusion_stability": fusion_stability,
        "fusion_stable_patterns": fusion_stable_patterns,
        "fusion_stable_pattern_influence": {
            "mean_prior": fusion_stable_patterns.get("mean_prior"),
            "latest_prior": fusion_stable_patterns.get("latest_prior"),
            "top_pattern_history": fusion_stable_patterns.get("top_pattern_history", []),
        },
        "fusion_stable_pattern_temporal": {
            "avg_temporal_weight": fusion_stable_patterns.get("avg_temporal_weight"),
            "latest_final_prior": fusion_stable_patterns.get("latest_final_prior"),
            "dominant_pattern_over_time": fusion_stable_patterns.get("dominant_pattern_over_time", []),
        },
        "fusion_stable_pattern_drift": {
            "latest_drift": fusion_stable_patterns.get("latest_drift"),
            "trend": fusion_stable_patterns.get("drift_trend"),
            "is_declining": fusion_stable_patterns.get("is_declining"),
        },
        "fusion_stable_pattern_forecast": {
            "predicted_stability": fusion_stable_patterns.get("predicted_stability"),
            "confidence": fusion_stable_patterns.get("confidence"),
        },
        "fusion_stable_pattern_forecast_influence": {
            "avg_forecast_prior": fusion_stable_patterns.get("avg_forecast_prior"),
            "latest_forecast_prior": fusion_stable_patterns.get("latest_forecast_prior"),
            "correlation_with_success": fusion_stable_patterns.get("correlation_with_success"),
            "avg_forecast_prior_raw": fusion_stable_patterns.get("avg_forecast_prior_raw"),
            "latest_forecast_prior_raw": fusion_stable_patterns.get("latest_forecast_prior_raw"),
            "damping_avg": fusion_stable_patterns.get("damping_avg"),
        },
        "fusion_forecast_stability": {
            "avg_stability": fusion_stable_patterns.get("avg_forecast_stability"),
            "latest": fusion_stable_patterns.get("latest_forecast_stability"),
            "volatility": fusion_stable_patterns.get("forecast_volatility"),
        },
        "fusion_global_stability_summary": {
            "avg": fusion_stable_patterns.get("global_stability_avg"),
            "latest": fusion_stable_patterns.get("global_stability_latest"),
            "class_distribution": fusion_stable_patterns.get("global_stability_class_distribution", {}),
            "trend": fusion_stable_patterns.get("global_stability_trend"),
        },
        "fusion_propagation_summary": {
            "avg_propagation_bias": fusion_stable_patterns.get("avg_propagation_bias"),
            "latest_propagation_bias": fusion_stable_patterns.get("latest_propagation_bias"),
            "avg_score_after_propagation": fusion_stable_patterns.get("avg_score_after_propagation"),
            "correlation_with_success": fusion_stable_patterns.get("propagation_success_corr"),
            "avg_mini_policy_bias": fusion_stable_patterns.get("avg_mini_policy_bias"),
            "avg_step_policy_bias": fusion_stable_patterns.get("avg_step_policy_bias"),
            "avg_mode_bias": fusion_stable_patterns.get("avg_mode_bias"),
            "avg_score_after_policy_distribution": fusion_stable_patterns.get(
                "avg_score_after_policy_distribution"
            ),
            "distribution_correlation_with_success": fusion_stable_patterns.get(
                "distribution_success_corr"
            ),
            "temporal_weight_avg": fusion_stable_patterns.get("temporal_weight_avg"),
            "temporal_weight_latest": fusion_stable_patterns.get("temporal_weight_latest"),
            "distribution_strength_trend": fusion_stable_patterns.get("distribution_strength_trend"),
            "avg_mini_policy_bias_final": fusion_stable_patterns.get("avg_mini_policy_bias_final"),
            "avg_step_policy_bias_final": fusion_stable_patterns.get("avg_step_policy_bias_final"),
            "avg_mode_policy_bias_final": fusion_stable_patterns.get("avg_mode_policy_bias_final"),
            "avg_distribution_reward": fusion_stable_patterns.get("avg_distribution_reward"),
            "avg_distribution_xp": fusion_stable_patterns.get("avg_distribution_xp"),
            "latest_distribution_xp": fusion_stable_patterns.get("latest_distribution_xp"),
            "avg_distribution_xp_boost": fusion_stable_patterns.get("avg_distribution_xp_boost"),
            "latest_distribution_xp_boost": fusion_stable_patterns.get("latest_distribution_xp_boost"),
            "avg_distribution_xp_alpha": fusion_stable_patterns.get("avg_distribution_xp_alpha"),
            "latest_distribution_xp_alpha": fusion_stable_patterns.get("latest_distribution_xp_alpha"),
            "avg_distribution_xp_decay": fusion_stable_patterns.get("avg_distribution_xp_decay"),
            "latest_distribution_xp_decay": fusion_stable_patterns.get("latest_distribution_xp_decay"),
            "avg_distribution_xp_alpha_gated": fusion_stable_patterns.get(
                "avg_distribution_xp_alpha_gated"
            ),
            "latest_distribution_xp_alpha_gated": fusion_stable_patterns.get(
                "latest_distribution_xp_alpha_gated"
            ),
            "avg_distribution_xp_decay_gated": fusion_stable_patterns.get(
                "avg_distribution_xp_decay_gated"
            ),
            "latest_distribution_xp_decay_gated": fusion_stable_patterns.get(
                "latest_distribution_xp_decay_gated"
            ),
            "avg_distribution_xp_boost_gated": fusion_stable_patterns.get(
                "avg_distribution_xp_boost_gated"
            ),
            "latest_distribution_xp_boost_gated": fusion_stable_patterns.get(
                "latest_distribution_xp_boost_gated"
            ),
            "avg_distribution_xp_alpha_regime": fusion_stable_patterns.get(
                "avg_distribution_xp_alpha_regime"
            ),
            "latest_distribution_xp_alpha_regime": fusion_stable_patterns.get(
                "latest_distribution_xp_alpha_regime"
            ),
            "avg_distribution_xp_decay_regime": fusion_stable_patterns.get(
                "avg_distribution_xp_decay_regime"
            ),
            "latest_distribution_xp_decay_regime": fusion_stable_patterns.get(
                "latest_distribution_xp_decay_regime"
            ),
            "avg_distribution_xp_boost_regime": fusion_stable_patterns.get(
                "avg_distribution_xp_boost_regime"
            ),
            "latest_distribution_xp_boost_regime": fusion_stable_patterns.get(
                "latest_distribution_xp_boost_regime"
            ),
            "avg_xp_stability_index": fusion_stable_patterns.get("avg_xp_stability_index"),
            "latest_xp_stability_index": fusion_stable_patterns.get("latest_xp_stability_index"),
            "xp_regime_count": fusion_stable_patterns.get("xp_regime_count"),
            "latest_xp_regime": fusion_stable_patterns.get("latest_xp_regime"),
            "avg_distribution_xp_adapted": fusion_stable_patterns.get("avg_distribution_xp_adapted"),
            "latest_distribution_xp_adapted": fusion_stable_patterns.get(
                "latest_distribution_xp_adapted"
            ),
            "avg_score_after_distribution_xp": fusion_stable_patterns.get(
                "avg_score_after_distribution_xp"
            ),
            "avg_score_after_distribution_xp_adapted": fusion_stable_patterns.get(
                "avg_score_after_distribution_xp_adapted"
            ),
            "avg_score_after_xp_stability_gate": fusion_stable_patterns.get(
                "avg_score_after_xp_stability_gate"
            ),
            "latest_score_after_xp_stability_gate": fusion_stable_patterns.get(
                "latest_score_after_xp_stability_gate"
            ),
            "avg_score_after_xp_regime": fusion_stable_patterns.get(
                "avg_score_after_xp_regime"
            ),
            "latest_score_after_xp_regime": fusion_stable_patterns.get(
                "latest_score_after_xp_regime"
            ),
            "xp_boost_success_corr": fusion_stable_patterns.get("xp_boost_success_corr"),
        },
        "meta_policy_summary": meta_policy_summary,
        "meta_policy_drift_summary": meta_policy_drift_summary,
        "meta_policy_transition_summary": meta_policy_transition_summary,
        "meta_policy_forecast_summary": meta_policy_forecast_summary,
        "meta_policy_influence_summary": meta_policy_influence_summary,
        "meta_policy_cross_influence_summary": meta_policy_cross_influence_summary,
        "meta_policy_mode_influence_summary": meta_policy_mode_influence_summary,
        "meta_policy_coherence_summary": meta_policy_coherence_summary,
        "meta_policy_optimizer_summary": meta_policy_optimizer_summary,
        "optimizer_stability_summary": optimizer_stability_summary,
        "optimizer_coupling_summary": optimizer_coupling_summary,
        "meta_policy_convergence_summary": meta_policy_convergence_summary,
        "evolution_trigger_learning_summary": evolution_trigger_learning_summary,
        "step_sequence_patterns": step_sequence_patterns,
        "step_interaction_patterns": step_interaction_patterns,
        "recommended_weights": recommendations,
    }

    out_json = Path(args.out_json)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out_text = Path(args.out_text)
    out_text.parent.mkdir(parents=True, exist_ok=True)
    out_text.write_text(report_text, encoding="utf-8")

    print(f"record_count={len(rows)}")
    print(f"summary_modes={len(summary)}")
    print(f"step_modes={len(step_summary)}")
    print(f"out_json={out_json}")
    print(f"out_text={out_text}")


if __name__ == "__main__":
    main()
