from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping, Tuple
import json

from no_stall_ai.no_stall.codegen.lambda_seq_xp import (
    DEFAULT_LAMBDA_XP_PATH,
    load_lambda_seq_xp,
    success_rate as lambda_success_rate,
)
from no_stall_ai.no_stall.codegen.beta_seq_xp import (
    DEFAULT_BETA_XP_PATH,
    beta_final,
)
from no_stall_ai.no_stall.codegen.beta_seq_meta import (
    DEFAULT_BETA_META_PATH,
    resolve_beta_meta,
)
from no_stall_ai.no_stall.codegen.beta_seq_hyper_meta import (
    DEFAULT_BETA_HYPER_PATH,
    resolve_hyper_params,
)

DEFAULT_SEQUENCE_STATE_PATH = Path("nostall_os/state/step_sequence_state.json")

MODE_BASE_WEIGHT = {
    "structure_opt": 0.10,
    "robust_opt": 0.05,
    "research_opt": 0.20,
    "creative_opt": 0.25,
}

CAUSE_BOOST = {
    "sigma_drop": 0.20,
    "cost_spike": 0.12,
    "mini_bias": 0.10,
    "structure_mismatch": 0.08,
    "unknown": 0.0,
    "none": 0.0,
    "law_reject": -0.10,
}

LAMBDA_MIN = 0.05
LAMBDA_MAX = 0.35


def _clip(value: float, lo: float = LAMBDA_MIN, hi: float = LAMBDA_MAX) -> float:
    return max(lo, min(hi, value))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _load_state(path: Path = DEFAULT_SEQUENCE_STATE_PATH) -> Dict[str, Any]:
    if not path.exists():
        return {"recent": [], "pattern_strategy_stats": {}}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"recent": [], "pattern_strategy_stats": {}}
    if not isinstance(payload, Mapping):
        return {"recent": [], "pattern_strategy_stats": {}}
    return {
        "recent": payload.get("recent", []),
        "pattern_strategy_stats": payload.get("pattern_strategy_stats", {}),
    }


def estimate_sequence_metrics(
    state_path: Path = DEFAULT_SEQUENCE_STATE_PATH,
) -> Tuple[float, float]:
    state = _load_state(state_path)
    stats = state.get("pattern_strategy_stats", {})
    success_sum = 0.0
    count_sum = 0.0
    if isinstance(stats, Mapping):
        for _, by_strategy in stats.items():
            if not isinstance(by_strategy, Mapping):
                continue
            for _, row in by_strategy.items():
                if not isinstance(row, Mapping):
                    continue
                success_sum += _safe_float(row.get("success"))
                count_sum += _safe_float(row.get("count"))
    sequence_success_rate = (success_sum / count_sum) if count_sum > 0 else 0.5

    recent = state.get("recent", [])
    drifts = []
    if isinstance(recent, list):
        for item in recent[-50:]:
            if isinstance(item, Mapping):
                drifts.append(abs(_safe_float(item.get("drift"))))
    drift_after_avg = (sum(drifts) / len(drifts)) if drifts else 0.0
    return sequence_success_rate, drift_after_avg


def compute_lambda_seq(
    *,
    strategy_mode: str,
    router_dominant_cause: str,
    sequence_success_rate: float,
    drift_after_avg: float,
) -> float:
    base = MODE_BASE_WEIGHT.get(str(strategy_mode or "").strip(), 0.15)
    boost = CAUSE_BOOST.get(str(router_dominant_cause or "unknown").strip(), 0.0)
    drift_penalty = max(0.0, min(1.0, float(drift_after_avg)))
    raw = (
        base
        + (0.20 * boost)
        + (0.25 * (float(sequence_success_rate) - 0.5))
        - (0.15 * drift_penalty)
    )
    return _clip(raw)


def dynamic_lambda_seq(
    *,
    strategy_mode: str,
    router_dominant_cause: str,
    state_path: Path = DEFAULT_SEQUENCE_STATE_PATH,
    lambda_xp_path: Path = DEFAULT_LAMBDA_XP_PATH,
    beta_xp_path: Path = DEFAULT_BETA_XP_PATH,
    beta_meta_path: Path = DEFAULT_BETA_META_PATH,
    beta_hyper_path: Path = DEFAULT_BETA_HYPER_PATH,
) -> tuple[float, Dict[str, float]]:
    sequence_success_rate, drift_after_avg = estimate_sequence_metrics(state_path=state_path)
    lam_dynamic = compute_lambda_seq(
        strategy_mode=strategy_mode,
        router_dominant_cause=router_dominant_cause,
        sequence_success_rate=sequence_success_rate,
        drift_after_avg=drift_after_avg,
    )
    xp_state = load_lambda_seq_xp(path=lambda_xp_path)
    mode_row = (xp_state.get("by_mode", {}) or {}).get(str(strategy_mode or "unknown"), {})
    cause_row = (xp_state.get("by_cause", {}) or {}).get(str(router_dominant_cause or "unknown"), {})

    mode_count = float(mode_row.get("count", 0.0) or 0.0)
    cause_count = float(cause_row.get("count", 0.0) or 0.0)
    mode_conf = min(1.0, mode_count / 20.0)
    cause_conf = min(1.0, cause_count / 20.0)
    mode_adjust = (lambda_success_rate(mode_row) - 0.5) * 0.12 * mode_conf
    cause_adjust = (lambda_success_rate(cause_row) - 0.5) * 0.10 * cause_conf
    base_mode_beta, gain_mode_beta, base_cause_beta, gain_cause_beta = resolve_beta_meta(
        mode=str(strategy_mode or "unknown"),
        cause=str(router_dominant_cause or "unknown"),
        path=beta_meta_path,
    )
    mode_alpha, mode_decay, cause_alpha, cause_decay = resolve_hyper_params(
        mode=str(strategy_mode or "unknown"),
        cause=str(router_dominant_cause or "unknown"),
        path=beta_hyper_path,
    )
    beta_mode_final = beta_final(
        axis="beta_mode",
        key=str(strategy_mode or "unknown"),
        path=beta_xp_path,
        base_beta=base_mode_beta,
        beta_gain=gain_mode_beta,
    )
    beta_cause_final = beta_final(
        axis="beta_cause",
        key=str(router_dominant_cause or "unknown"),
        path=beta_xp_path,
        base_beta=base_cause_beta,
        beta_gain=gain_cause_beta,
    )
    lam = _clip(lam_dynamic + (beta_mode_final * mode_adjust) + (beta_cause_final * cause_adjust))
    return lam, {
        "lambda_seq_dynamic": lam_dynamic,
        "lambda_seq_mode_adjust": mode_adjust,
        "lambda_seq_cause_adjust": cause_adjust,
        "beta_mode_final": beta_mode_final,
        "beta_cause_final": beta_cause_final,
        "base_beta_mode_used": base_mode_beta,
        "beta_gain_mode_used": gain_mode_beta,
        "base_beta_cause_used": base_cause_beta,
        "beta_gain_cause_used": gain_cause_beta,
        "alpha_mode_used": mode_alpha,
        "decay_mode_used": mode_decay,
        "alpha_cause_used": cause_alpha,
        "decay_cause_used": cause_decay,
        "sequence_success_rate": sequence_success_rate,
        "drift_after_avg": drift_after_avg,
        "mode_count": mode_count,
        "cause_count": cause_count,
    }
