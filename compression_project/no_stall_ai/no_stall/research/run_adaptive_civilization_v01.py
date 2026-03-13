from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from ..civilization.parallel_civilization_runner_v01 import run_parallel_civilizations_v01
from ..civilization.in_memory_state_store_v01 import InMemoryStateStoreV01
from ..civilization.civilization_branch_explorer_v01 import run_civilization_branch_explorer_v01
from ..civilization.civilization_state_merger_v01 import merge_top_k_civilization_state_v01


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_float(v: Any, d: float = 0.0) -> float:
    try:
        if v is None:
            return d
        return float(v)
    except (TypeError, ValueError):
        return d


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(row, ensure_ascii=False) + "\n")


def _winner_stay_rate(generation_competition: List[Dict[str, Any]]) -> float:
    winners = [str(r.get("winner_civilization_id", "")).strip() for r in generation_competition if isinstance(r, dict)]
    winners = [w for w in winners if w]
    if len(winners) < 2:
        return 0.0
    stay = 0
    total = 0
    for i in range(1, len(winners)):
        total += 1
        if winners[i] == winners[i - 1]:
            stay += 1
    return (stay / total) if total > 0 else 0.0


def _classify_phase(
    *,
    best_selection_score: float,
    winner_stay_rate: float,
    stable_stay_threshold: float,
    collapse_score_floor: float,
) -> str:
    if best_selection_score < collapse_score_floor:
        return "collapse"
    if winner_stay_rate >= stable_stay_threshold:
        return "stable"
    return "cyclic"


def _clamp_rate(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _score_variance(values: List[float]) -> float:
    if not values:
        return 0.0
    n = float(len(values))
    mean = sum(values) / n
    return max(0.0, sum((v - mean) ** 2 for v in values) / n)


def _collect_valid_ranked_rows(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    skip_statuses = {"timeout_skipped", "not_selected", "timeout_running_skipped"}
    out: List[Dict[str, Any]] = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        status = str(r.get("status", "")).strip().lower()
        if status in skip_statuses:
            continue
        out.append(r)
    return out


def _norm_minmax(v: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 0.0
    return max(0.0, min(1.0, (float(v) - float(lo)) / (float(hi) - float(lo))))


def _score_entropy(rows: List[Dict[str, Any]]) -> float:
    if not rows:
        return 0.0
    scores = [_safe_float(r.get("score", 0.0), 0.0) for r in rows]
    if not scores:
        return 0.0
    m = max(scores)
    exps = [pow(2.718281828459045, s - m) for s in scores]
    z = sum(exps)
    if z <= 0.0:
        return 0.0
    probs = [v / z for v in exps]
    entropy = 0.0
    for p in probs:
        if p > 0.0:
            entropy -= p * math.log(p)
    return max(0.0, float(entropy))


def run_adaptive_civilization_v01(
    *,
    cycles: int = 10,
    migration_rate_init: float = 0.05,
    migration_rate_floor: float = 0.0,
    merge_rate_init: float = 0.05,
    rate_delta: float = 0.01,
    civilization_count: int = 6,
    max_parallel: int = 3,
    generations: int = 8,
    mutation_rate: float = 0.10,
    environment_count: int = 3,
    stable_stay_threshold: float = 0.75,
    collapse_score_floor: float = 0.20,
    innovation_density_target_low: float = 0.0,
    innovation_density_target_high: float = 1.0,
    diversity_target_low: float = 0.0,
    diversity_target_high: float = 1.0,
    branch_score_variance_target_low: float = 0.0,
    branch_score_variance_target_high: float = 1.0,
    fitness_target_low: float = 0.0,
    fitness_target_high: float = 1.0,
    objective_weight_innovation: float = 0.40,
    objective_weight_diversity: float = 0.30,
    objective_weight_branch_variance: float = 0.0,
    objective_weight_fitness: float = 0.30,
    branch_explorer_enabled: bool = False,
    branch_fork_count: int = 10,
    branch_top_k: int = 3,
    branch_max_parallel: int = 5,
    branch_eval_max_branches: int = 0,
    branch_eval_timeout_sec: float = 0.0,
    branch_ladder_size: int = 5,
    branch_variance_scale: float = 1.0,
    branch_variance_mode: str = "anti",
    branch_ladder_jitter: float = 0.0,
    branch_ladder_shape_jitter: float = 0.0,
    branch_ladder_scale_min: float = 1.0,
    branch_ladder_scale_max: float = 1.0,
    branch_selection_temperature: float = 0.0,
    fast_eval: bool = False,
    branch_eval_timeout_requested: float | None = None,
    exploration_trigger_enabled: bool = False,
    exploration_trigger_zero_innovation_cycles: int = 3,
    exploration_boost_cycles: int = 2,
    exploration_cooldown_cycles: int = 0,
    exploration_selection_temperature: float = 0.8,
    exploration_decay_enabled: bool = False,
    exploration_decay_factor: float = 0.7,
    exploration_decay_min_temperature: float = 0.3,
    sandbox_breaker_enabled: bool = False,
    sandbox_breaker_config_path: str = "no_stall/research/sandbox_breaker/sandbox_config_v01.json",
    sandbox_breaker_seed: int = 7,
    sandbox_breaker_score_blend_alpha: float = 0.25,
    sandbox_breaker_migration_rate: float = 0.20,
    sandbox_breaker_max_destructions_per_cycle: int = 2,
    sandbox_breaker_post_switch_settling_cycles: int = 0,
    sandbox_breaker_post_switch_destruction_scale: float = 0.30,
    sandbox_breaker_post_switch_migration_scale: float = 0.50,
    sandbox_breaker_post_switch_refinement_cycles: int = 0,
    sandbox_breaker_post_switch_refinement_mutation_scale: float = 0.50,
    sandbox_breaker_post_switch_refinement_branch_bonus: int = 1,
    sandbox_breaker_post_switch_threshold_break_bias_cycles: int = 0,
    sandbox_breaker_post_switch_threshold_break_score_bonus: float = 0.0,
    sandbox_breaker_event_log_jsonl: str = "no_stall/research/sandbox_breaker_event_log_v01.jsonl",
    branch_output_root_dir: str = "no_stall/research/branch_explorer_adaptive_v01",
    output_root_dir: str = "no_stall/research/adaptive_civilization_v01",
    control_event_log_jsonl: str = "no_stall/research/control_event_log_v01.jsonl",
    output_summary_json: str = "no_stall/research/adaptive_civilization_summary_v01.json",
) -> Dict[str, Any]:
    run_started_at = _now_iso()
    wall_start = time.perf_counter()
    out_root = Path(output_root_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    control_log_path = Path(control_event_log_jsonl)
    summary_path = Path(output_summary_json)
    summary_path.parent.mkdir(parents=True, exist_ok=True)

    profiles_base = [
        "reasoning_heavy",
        "exploration_heavy",
        "generalization_heavy",
        "coding_heavy",
        "planning_heavy",
        "analysis_heavy",
    ]
    env_n = max(1, int(environment_count))
    env_profiles = ",".join(profiles_base[i % len(profiles_base)] for i in range(env_n))

    floor = _clamp_rate(migration_rate_floor)
    migration_rate = max(floor, _clamp_rate(migration_rate_init))
    merge_rate = _clamp_rate(merge_rate_init)
    events: List[Dict[str, Any]] = []
    store = InMemoryStateStoreV01()
    current_state_id = store.create(
        payload={
            "runner_config": {
                "civilization_count": int(civilization_count),
                "max_parallel": int(max_parallel),
                "generations": int(generations),
                "mutation_rate": float(mutation_rate),
                "migration_rate": float(migration_rate),
                "merge_rate": float(merge_rate),
                "environment_profiles": env_profiles,
            }
        },
        label="adaptive_base_state",
    )
    branch_score_variance = 0.0
    zero_innovation_streak = 0
    exploration_cycles_left = 0
    exploration_cooldown_left = 0
    exploration_burst_total = 0
    exploration_starts: List[int] = []
    exploration_durations: List[int] = []
    _current_exploration_duration = 0
    _prev_exploration_mode = False
    _prev_winner_branch_id: str | None = None

    for cycle in range(1, max(1, int(cycles)) + 1):
        run_dir = out_root / f"cycle_{cycle:03d}"
        summary = run_parallel_civilizations_v01(
            civilization_count=max(1, int(civilization_count)),
            max_parallel=max(1, int(max_parallel)),
            generations=max(1, int(generations)),
            mutation_enabled=True,
            mutation_rate=float(mutation_rate),
            base_output_dir=str(run_dir / "parallel_runs_v01"),
            multi_civ_summary_json=str(run_dir / "multi_civ_summary_v01.json"),
            multi_civ_history_jsonl=str(run_dir / "multi_civ_history_v01.jsonl"),
            dashboard_html=str(run_dir / "parallel_civilizations_dashboard_v01.html"),
            dashboard_json=str(run_dir / "parallel_civilizations_dashboard_v01.json"),
            environment_variation_enabled=(env_n > 1),
            environment_profiles=env_profiles,
            migration_enabled=(migration_rate > 0.0),
            migration_rate=float(migration_rate),
            merge_enabled=(merge_rate > 0.0),
            merge_rate=float(merge_rate),
            sandbox_breaker_enabled=bool(sandbox_breaker_enabled),
            sandbox_breaker_config_path=str(sandbox_breaker_config_path),
            sandbox_breaker_seed=int(sandbox_breaker_seed),
            sandbox_breaker_score_blend_alpha=float(sandbox_breaker_score_blend_alpha),
            sandbox_breaker_migration_rate=float(sandbox_breaker_migration_rate),
            sandbox_breaker_max_destructions_per_cycle=int(sandbox_breaker_max_destructions_per_cycle),
            sandbox_breaker_post_switch_settling_cycles=int(sandbox_breaker_post_switch_settling_cycles),
            sandbox_breaker_post_switch_destruction_scale=float(sandbox_breaker_post_switch_destruction_scale),
            sandbox_breaker_post_switch_migration_scale=float(sandbox_breaker_post_switch_migration_scale),
            sandbox_breaker_post_switch_refinement_cycles=int(sandbox_breaker_post_switch_refinement_cycles),
            sandbox_breaker_post_switch_refinement_mutation_scale=float(
                sandbox_breaker_post_switch_refinement_mutation_scale
            ),
            sandbox_breaker_post_switch_refinement_branch_bonus=int(sandbox_breaker_post_switch_refinement_branch_bonus),
            sandbox_breaker_post_switch_threshold_break_bias_cycles=int(
                sandbox_breaker_post_switch_threshold_break_bias_cycles
            ),
            sandbox_breaker_post_switch_threshold_break_score_bonus=float(
                sandbox_breaker_post_switch_threshold_break_score_bonus
            ),
            sandbox_breaker_event_log_jsonl=str(sandbox_breaker_event_log_jsonl),
        )

        generation_competition = summary.get("generation_competition", [])
        if not isinstance(generation_competition, list):
            generation_competition = []
        stay_rate = _winner_stay_rate(generation_competition)
        best_sel = _safe_float(summary.get("kpi", {}).get("best_selection_score", 0.0), 0.0)
        species_count = _safe_float(summary.get("speciation", {}).get("species_count", 0), 0.0)
        civ_count = _safe_float(summary.get("kpi", {}).get("civilization_count", civilization_count), float(civilization_count))
        unique_winners = len(
            {
                str(r.get("winner_civilization_id", "")).strip()
                for r in generation_competition
                if isinstance(r, dict) and str(r.get("winner_civilization_id", "")).strip()
            }
        )
        fallback_diversity = unique_winners / max(1.0, _safe_float(civ_count, 1.0))
        diversity_metric = (species_count / max(1.0, civ_count)) if species_count > 0 else fallback_diversity
        innovation_event_count = _safe_float(summary.get("observation_logs", {}).get("innovation_event_count", 0), 0.0)
        innovation_density = innovation_event_count / max(1, int(generations))
        prev_zero_innovation_streak = zero_innovation_streak
        if innovation_density <= 0.0:
            zero_innovation_streak += 1
        else:
            zero_innovation_streak = 0

        if bool(exploration_trigger_enabled):
            z_thr = max(1, int(exploration_trigger_zero_innovation_cycles))
            b_len = max(1, int(exploration_boost_cycles))
            edge_crossed = (
                prev_zero_innovation_streak < z_thr
                and zero_innovation_streak >= z_thr
            )
            if (
                edge_crossed
                and exploration_cycles_left <= 0
                and exploration_cooldown_left <= 0
            ):
                exploration_cycles_left = b_len
                exploration_burst_total = b_len
        phase = _classify_phase(
            best_selection_score=best_sel,
            winner_stay_rate=stay_rate,
            stable_stay_threshold=float(stable_stay_threshold),
            collapse_score_floor=float(collapse_score_floor),
        )

        prev_mig = migration_rate
        prev_mer = merge_rate
        action = "hold"
        target_low = _safe_float(innovation_density_target_low, 0.0)
        target_high = _safe_float(innovation_density_target_high, 1.0)
        if target_low > target_high:
            target_low, target_high = target_high, target_low
        div_low = _safe_float(diversity_target_low, 0.0)
        div_high = _safe_float(diversity_target_high, 1.0)
        if div_low > div_high:
            div_low, div_high = div_high, div_low
        var_low = _safe_float(branch_score_variance_target_low, 0.0)
        var_high = _safe_float(branch_score_variance_target_high, 1.0)
        if var_low > var_high:
            var_low, var_high = var_high, var_low
        fit_low = _safe_float(fitness_target_low, 0.0)
        fit_high = _safe_float(fitness_target_high, 1.0)
        if fit_low > fit_high:
            fit_low, fit_high = fit_high, fit_low

        w_innov = max(0.0, _safe_float(objective_weight_innovation, 0.0))
        w_div = max(0.0, _safe_float(objective_weight_diversity, 0.0))
        w_var = max(0.0, _safe_float(objective_weight_branch_variance, 0.0))
        w_fit = max(0.0, _safe_float(objective_weight_fitness, 0.0))
        w_sum = max(1e-9, w_innov + w_div + w_var + w_fit)
        w_innov, w_div, w_var, w_fit = (
            w_innov / w_sum,
            w_div / w_sum,
            w_var / w_sum,
            w_fit / w_sum,
        )

        def _band_error(value: float, low: float, high: float) -> Dict[str, float]:
            bw = max(1e-9, high - low)
            if value < low:
                err = low - value
                return {"error": err, "gain": min(1.0, err / bw), "state": -1.0}
            if value > high:
                err = value - high
                return {"error": err, "gain": min(1.0, err / bw), "state": 1.0}
            return {"error": 0.0, "gain": 0.0, "state": 0.0}

        innov_band = _band_error(innovation_density, target_low, target_high)
        div_band = _band_error(diversity_metric, div_low, div_high)
        var_band = _band_error(branch_score_variance, var_low, var_high)
        fit_band = _band_error(best_sel, fit_low, fit_high)

        # Control signal sign conventions:
        # + : increase rate, - : decrease rate
        innov_signal = 0.0
        if innov_band["state"] < 0:
            innov_signal = innov_band["gain"]
        elif innov_band["state"] > 0:
            innov_signal = -innov_band["gain"]

        div_mig_signal = 0.0
        div_merge_signal = 0.0
        if div_band["state"] < 0:
            div_mig_signal = div_band["gain"]
            div_merge_signal = 0.5 * div_band["gain"]
        elif div_band["state"] > 0:
            div_mig_signal = -div_band["gain"]
            div_merge_signal = -0.25 * div_band["gain"]

        var_mig_signal = 0.0
        var_merge_signal = 0.0
        if var_band["state"] < 0:
            var_mig_signal = var_band["gain"]
            var_merge_signal = 0.5 * var_band["gain"]
        elif var_band["state"] > 0:
            var_mig_signal = -var_band["gain"]
            var_merge_signal = -0.25 * var_band["gain"]

        fit_signal = 0.0
        if fit_band["state"] < 0:
            fit_signal = -fit_band["gain"]

        mig_signal = (
            (w_innov * innov_signal)
            + (w_div * div_mig_signal)
            + (w_var * var_mig_signal)
            + (w_fit * fit_signal)
        )
        merge_signal = (
            (w_innov * innov_signal)
            + (w_div * div_merge_signal)
            + (w_var * var_merge_signal)
            + (w_fit * fit_signal)
        )
        weighted_error = (
            (w_innov * innov_band["error"])
            + (w_div * div_band["error"])
            + (w_var * var_band["error"])
            + (w_fit * fit_band["error"])
        )
        innovation_only = (
            innov_band["gain"] > 0.0
            and div_band["gain"] == 0.0
            and var_band["gain"] == 0.0
            and fit_band["gain"] == 0.0
        )

        if abs(mig_signal) > 1e-9 or abs(merge_signal) > 1e-9:
            migration_rate = max(floor, _clamp_rate(migration_rate + float(rate_delta) * mig_signal))
            merge_rate = _clamp_rate(merge_rate + float(rate_delta) * merge_signal)
            if innovation_only and innov_signal > 0.0:
                action = "innovation_increase"
            elif innovation_only and innov_signal < 0.0:
                action = "innovation_decrease"
            else:
                action = "multi_objective_adjust"
        elif phase == "collapse":
            migration_rate = max(floor, _clamp_rate(migration_rate - float(rate_delta)))
            merge_rate = _clamp_rate(merge_rate - float(rate_delta))
            action = "decrease_both"
        elif phase == "stable":
            merge_rate = _clamp_rate(merge_rate + float(rate_delta))
            migration_rate = max(floor, _clamp_rate(migration_rate + float(rate_delta) * 0.5))
            action = "increase_merge_bias"

        action_gain = min(1.0, max(abs(mig_signal), abs(merge_signal)))

        exploration_mode = bool(exploration_cycles_left > 0)
        if exploration_mode and not _prev_exploration_mode:
            exploration_starts.append(int(cycle))
            _current_exploration_duration = 0
        if exploration_mode:
            _current_exploration_duration += 1
        if (not exploration_mode) and _prev_exploration_mode:
            exploration_durations.append(int(_current_exploration_duration))
            _current_exploration_duration = 0
        _prev_exploration_mode = exploration_mode

        row = {
            "version": "v0.1",
            "timestamp": _now_iso(),
            "cycle": int(cycle),
            "phase": phase,
            "best_selection_score": round(best_sel, 6),
            "winner_stay_rate_lag1": round(stay_rate, 6),
            "innovation_density": round(innovation_density, 6),
            "branch_score_variance": round(branch_score_variance, 6),
            "exploration_mode": exploration_mode,
            "target_band": [round(target_low, 6), round(target_high, 6)],
            "error": round(weighted_error, 6),
            "action_gain": round(action_gain, 6),
            "action": action,
            "migration_rate_before": round(prev_mig, 6),
            "merge_rate_before": round(prev_mer, 6),
            "migration_rate_after": round(migration_rate, 6),
            "merge_rate_after": round(merge_rate, 6),
            "objective_errors": {
                "innovation": {
                    "value": round(innovation_density, 6),
                    "target_band": [round(target_low, 6), round(target_high, 6)],
                    "error": round(innov_band["error"], 6),
                    "gain": round(innov_band["gain"], 6),
                    "signal": round(innov_signal, 6),
                },
                "diversity": {
                    "value": round(diversity_metric, 6),
                    "target_band": [round(div_low, 6), round(div_high, 6)],
                    "error": round(div_band["error"], 6),
                    "gain": round(div_band["gain"], 6),
                    "migration_signal": round(div_mig_signal, 6),
                    "merge_signal": round(div_merge_signal, 6),
                },
                "branch_variance": {
                    "value": round(branch_score_variance, 6),
                    "target_band": [round(var_low, 6), round(var_high, 6)],
                    "error": round(var_band["error"], 6),
                    "gain": round(var_band["gain"], 6),
                    "migration_signal": round(var_mig_signal, 6),
                    "merge_signal": round(var_merge_signal, 6),
                },
                "fitness": {
                    "value": round(best_sel, 6),
                    "target_band": [round(fit_low, 6), round(fit_high, 6)],
                    "error": round(fit_band["error"], 6),
                    "gain": round(fit_band["gain"], 6),
                    "signal": round(fit_signal, 6),
                },
            },
            "weighted_error": round(weighted_error, 6),
            "weighted_signals": {
                "migration": round(mig_signal, 6),
                "merge": round(merge_signal, 6),
            },
            "branch_explorer": {"enabled": bool(branch_explorer_enabled)},
            "burst_threshold": 1e-3,
            "burst_flag": False,
        }

        if bool(branch_explorer_enabled):
            active_selection_temp = max(0.0, float(branch_selection_temperature))
            if exploration_cycles_left > 0:
                boosted_temp = max(0.0, float(exploration_selection_temperature))
                if bool(exploration_decay_enabled) and exploration_burst_total > 0:
                    step = max(0, int(exploration_burst_total - exploration_cycles_left))
                    decay = max(0.0, float(exploration_decay_factor))
                    decayed = boosted_temp * (decay ** step)
                    decayed = max(float(exploration_decay_min_temperature), decayed)
                    boosted_temp = max(0.0, decayed)
                active_selection_temp = max(active_selection_temp, boosted_temp)
            # Sync current control rates into base state before branching.
            current_payload = store.get(current_state_id)
            rcfg = current_payload.get("runner_config", {})
            if not isinstance(rcfg, dict):
                rcfg = {}
                current_payload["runner_config"] = rcfg
            rcfg["migration_rate"] = round(migration_rate, 6)
            rcfg["merge_rate"] = round(merge_rate, 6)
            rcfg["civilization_count"] = int(civilization_count)
            rcfg["max_parallel"] = int(max_parallel)
            rcfg["generations"] = int(generations)
            rcfg["mutation_rate"] = float(mutation_rate)
            rcfg["environment_profiles"] = env_profiles
            store.update(current_state_id, payload=current_payload)

            explorer_result = run_civilization_branch_explorer_v01(
                store=store,
                base_state_id=current_state_id,
                fork_count=max(1, int(branch_fork_count)),
                max_parallel=max(1, int(branch_max_parallel)),
                output_root_dir=str(Path(branch_output_root_dir) / f"cycle_{cycle:03d}"),
                top_k=max(1, int(branch_top_k)),
                eval_max_branches=max(0, int(branch_eval_max_branches)),
                eval_timeout_sec=max(0.0, float(branch_eval_timeout_sec)),
                branch_ladder_size=max(3, int(branch_ladder_size)),
                branch_variance_scale=max(0.0, float(branch_variance_scale)),
                branch_variance_mode=str(branch_variance_mode or "anti"),
                branch_ladder_jitter=max(0.0, float(branch_ladder_jitter)),
                branch_ladder_shape_jitter=max(0.0, float(branch_ladder_shape_jitter)),
                branch_ladder_scale_min=max(0.0, float(branch_ladder_scale_min)),
                branch_ladder_scale_max=max(0.0, float(branch_ladder_scale_max)),
                selection_temperature=active_selection_temp,
                selection_seed=int(cycle),
            )
            winners = explorer_result.get("ranking", {}).get("winners", [])
            merged = merge_top_k_civilization_state_v01(
                winners=winners if isinstance(winners, list) else [],
                base_payload=store.get(current_state_id),
            )
            next_state_id = store.create(
                payload=merged["payload"],
                parent_state_id=current_state_id,
                label=f"adaptive_merged_cycle_{cycle:03d}",
            )
            current_state_id = next_state_id
            merged_cfg = merged["payload"].get("runner_config", {})
            if isinstance(merged_cfg, dict):
                migration_rate = max(
                    floor,
                    _clamp_rate(_safe_float(merged_cfg.get("migration_rate", migration_rate), migration_rate)),
                )
                merge_rate = _clamp_rate(_safe_float(merged_cfg.get("merge_rate", merge_rate), merge_rate))
            ranked_rows = explorer_result.get("ranking", {}).get("ranked", [])
            if isinstance(ranked_rows, list):
                valid_ranked = _collect_valid_ranked_rows(ranked_rows)
                status_counts: Dict[str, int] = {}
                for rr in ranked_rows:
                    if not isinstance(rr, dict):
                        continue
                    st = str(rr.get("status", "unknown")).strip().lower() or "unknown"
                    status_counts[st] = int(status_counts.get(st, 0)) + 1
                ranked_score_values = sorted(
                    [_safe_float(r.get("score", 0.0), 0.0) for r in ranked_rows],
                    reverse=True,
                )
                score_values = [_safe_float(r.get("score", 0.0), 0.0) for r in valid_ranked]
                innov_values = [_safe_float(r.get("innovation_density", 0.0), 0.0) for r in valid_ranked]
                div_values = [_safe_float(r.get("lineage_diversity", 0.0), 0.0) for r in valid_ranked]
                fit_values = [_safe_float(r.get("best_selection_score", 0.0), 0.0) for r in valid_ranked]
                score_contrib_values = [_safe_float(r.get("score_contrib", 0.0), 0.0) for r in valid_ranked]
                validated_contrib_values = [_safe_float(r.get("validated_contrib", 0.0), 0.0) for r in valid_ranked]
                law_contrib_values = [_safe_float(r.get("law_contrib", 0.0), 0.0) for r in valid_ranked]
                tput_contrib_values = [_safe_float(r.get("tput_contrib", 0.0), 0.0) for r in valid_ranked]
                breach_contrib_values = [_safe_float(r.get("breach_contrib", 0.0), 0.0) for r in valid_ranked]
                valid_score_values_sorted = sorted(score_values, reverse=True)
                branch_score_variance = round(_score_variance(score_values), 6)
                branch_score_variance_valid = round(_score_variance(score_values), 6)
                winner_branch_id = str(
                    (valid_ranked[0].get("branch_state_id", "") if valid_ranked else "")
                ).strip()
                top1 = _safe_float(valid_ranked[0].get("score", 0.0), 0.0) if valid_ranked else 0.0
                top2 = _safe_float(valid_ranked[1].get("score", 0.0), 0.0) if len(valid_ranked) > 1 else top1
                score_gap_top1_top2 = max(0.0, top1 - top2)
                score_ratio_top1_top2 = (top1 / top2) if top2 > 1e-9 else 1.0
                winner_change = bool(_prev_winner_branch_id is not None and winner_branch_id and winner_branch_id != _prev_winner_branch_id)
                if winner_branch_id:
                    _prev_winner_branch_id = winner_branch_id
                score_entropy = round(_score_entropy(valid_ranked), 6)
                feature_variances = {
                    "innovation_density": round(_score_variance(innov_values), 6),
                    "lineage_diversity": round(_score_variance(div_values), 6),
                    "best_selection_score": round(_score_variance(fit_values), 6),
                    "score_contrib": round(_score_variance(score_contrib_values), 6),
                    "validated_contrib": round(_score_variance(validated_contrib_values), 6),
                    "law_contrib": round(_score_variance(law_contrib_values), 6),
                    "tput_contrib": round(_score_variance(tput_contrib_values), 6),
                    "breach_contrib": round(_score_variance(breach_contrib_values), 6),
                }
                top_row = valid_ranked[0] if valid_ranked else {}
                row["selection_score_total"] = round(
                    _safe_float(top_row.get("selection_score_total", 0.0), 0.0), 6
                )
                row["avg_winner_score"] = round(_safe_float(top_row.get("avg_winner_score", 0.0), 0.0), 6)
                row["validation_count"] = int(_safe_float(top_row.get("validation_count", 0.0), 0.0))
                row["validated_count"] = int(_safe_float(top_row.get("validated_count", 0.0), 0.0))
                row["validated_rate"] = round(_safe_float(top_row.get("validated_rate", 0.0), 0.0), 6)
                row["law_candidate_count"] = int(_safe_float(top_row.get("law_candidate_count", 0.0), 0.0))
                row["score_contrib"] = round(_safe_float(top_row.get("score_contrib", 0.0), 0.0), 6)
                row["validated_contrib"] = round(_safe_float(top_row.get("validated_contrib", 0.0), 0.0), 6)
                row["law_contrib"] = round(_safe_float(top_row.get("law_contrib", 0.0), 0.0), 6)
                row["tput_contrib"] = round(_safe_float(top_row.get("tput_contrib", 0.0), 0.0), 6)
                row["breach_contrib"] = round(_safe_float(top_row.get("breach_contrib", 0.0), 0.0), 6)
                row["raw_score"] = round(_safe_float(top_row.get("raw_score", 0.0), 0.0), 6)
                row["raw_validated"] = round(_safe_float(top_row.get("raw_validated", 0.0), 0.0), 6)
                row["raw_law"] = round(_safe_float(top_row.get("raw_law", 0.0), 0.0), 6)
                row["raw_tput"] = round(_safe_float(top_row.get("raw_tput", 0.0), 0.0), 6)
                row["raw_breach"] = round(_safe_float(top_row.get("raw_breach", 0.0), 0.0), 6)
                row["norm_score"] = round(_safe_float(top_row.get("norm_score", 0.0), 0.0), 6)
                row["norm_validated"] = round(_safe_float(top_row.get("norm_validated", 0.0), 0.0), 6)
                row["norm_law"] = round(_safe_float(top_row.get("norm_law", 0.0), 0.0), 6)
                row["norm_tput"] = round(_safe_float(top_row.get("norm_tput", 0.0), 0.0), 6)
                row["norm_breach"] = round(_safe_float(top_row.get("norm_breach", 0.0), 0.0), 6)
                used_fallback = bool(
                    _safe_float(row.get("selection_score_total", 0.0), 0.0) > 0.0
                    and _safe_float(row.get("raw_score", 0.0), 0.0) <= 0.0
                    and _safe_float(row.get("raw_validated", 0.0), 0.0) <= 0.0
                    and _safe_float(row.get("raw_law", 0.0), 0.0) <= 0.0
                )
                raw_dead_reason = "none"
                if used_fallback:
                    if _safe_float(row.get("validated_rate", 0.0), 0.0) <= 0.0:
                        raw_dead_reason = "validated_zero"
                    elif _safe_float(row.get("avg_winner_score", 0.0), 0.0) <= 0.0:
                        raw_dead_reason = "winner_score_zero"
                    elif int(_safe_float(row.get("law_candidate_count", 0.0), 0.0)) <= 0:
                        raw_dead_reason = "law_candidate_zero"
                    else:
                        raw_dead_reason = "unknown_zero_path"
                top_row_dead_reason = str(top_row.get("raw_dead_reason", "")).strip().lower()
                if top_row_dead_reason and top_row_dead_reason != "none":
                    raw_dead_reason = top_row_dead_reason
            else:
                valid_ranked = []
                status_counts = {}
                ranked_score_values = []
                valid_score_values_sorted = []
                branch_score_variance_valid = 0.0
                winner_branch_id = ""
                score_gap_top1_top2 = 0.0
                score_ratio_top1_top2 = 1.0
                winner_change = False
                score_entropy = 0.0
                feature_variances = {
                    "innovation_density": 0.0,
                    "lineage_diversity": 0.0,
                    "best_selection_score": 0.0,
                    "score_contrib": 0.0,
                    "validated_contrib": 0.0,
                    "law_contrib": 0.0,
                    "tput_contrib": 0.0,
                    "breach_contrib": 0.0,
                }
                row["selection_score_total"] = 0.0
                row["avg_winner_score"] = 0.0
                row["validation_count"] = 0
                row["validated_count"] = 0
                row["validated_rate"] = 0.0
                row["law_candidate_count"] = 0
                row["score_contrib"] = 0.0
                row["validated_contrib"] = 0.0
                row["law_contrib"] = 0.0
                row["tput_contrib"] = 0.0
                row["breach_contrib"] = 0.0
                row["raw_score"] = 0.0
                row["raw_validated"] = 0.0
                row["raw_law"] = 0.0
                row["raw_tput"] = 0.0
                row["raw_breach"] = 0.0
                row["norm_score"] = 0.0
                row["norm_validated"] = 0.0
                row["norm_law"] = 0.0
                row["norm_tput"] = 0.0
                row["norm_breach"] = 0.0
                used_fallback = False
                raw_dead_reason = "no_valid_ranked"
            row["branch_score_variance_valid"] = float(branch_score_variance_valid)
            row["burst_flag"] = bool(branch_score_variance_valid > 1e-3)
            row["branch_feature_variance"] = feature_variances
            generated_branch_count = int(explorer_result.get("fork_count", 0))
            ranked_branch_count = int(len(ranked_rows)) if isinstance(ranked_rows, list) else 0
            raw_input_count = int(len(valid_ranked))
            row["branch_explorer"] = {
                "enabled": True,
                "fork_count": generated_branch_count,
                "generated_branch_count": generated_branch_count,
                "candidate_count": generated_branch_count,
                "raw_input_count": raw_input_count,
                "evaluated_branch_count": int(explorer_result.get("evaluated_branch_count", 0)),
                "timeout_reached": bool(explorer_result.get("timeout_reached", False)),
                "branch_ranked_count": ranked_branch_count,
                "branch_executed_count": raw_input_count,
                "branch_skipped_count": int(max(0, ranked_branch_count - raw_input_count)),
                "winner_count": int(merged.get("merge_meta", {}).get("winner_count", 0)),
                "merged_migration_rate": round(_safe_float(merged.get("merge_meta", {}).get("merged_migration_rate", migration_rate), migration_rate), 6),
                "merged_merge_rate": round(_safe_float(merged.get("merge_meta", {}).get("merged_merge_rate", merge_rate), merge_rate), 6),
                "ladder_size": int(max(3, int(branch_ladder_size))),
                "variance_scale": float(max(0.0, float(branch_variance_scale))),
                "variance_mode": str(branch_variance_mode or "anti"),
                "ladder_jitter": float(max(0.0, float(branch_ladder_jitter))),
                "ladder_shape_jitter": float(max(0.0, float(branch_ladder_shape_jitter))),
                "ladder_scale_min": float(max(0.0, float(branch_ladder_scale_min))),
                "ladder_scale_max": float(max(0.0, float(branch_ladder_scale_max))),
                "selection_temperature": float(active_selection_temp),
                "state_id_after_merge": current_state_id,
                "winner_branch_id": winner_branch_id,
                "winner_change": bool(winner_change),
                "score_gap_top1_top2": round(score_gap_top1_top2, 6),
                "score_ratio_top1_top2": round(score_ratio_top1_top2, 6),
                "branch_score_entropy": float(score_entropy),
                "used_fallback": bool(used_fallback),
                "raw_dead_reason": str(raw_dead_reason),
                "status_counts": status_counts,
                "branch_scores_ranked_sorted": [round(v, 6) for v in ranked_score_values],
                "branch_scores_valid_sorted": [round(v, 6) for v in valid_score_values_sorted],
            }
        else:
            row["branch_score_variance_valid"] = float(branch_score_variance)
            row["branch_feature_variance"] = {
                "innovation_density": 0.0,
                "lineage_diversity": 0.0,
                "best_selection_score": 0.0,
                "score_contrib": 0.0,
                "validated_contrib": 0.0,
                "law_contrib": 0.0,
                "tput_contrib": 0.0,
                "breach_contrib": 0.0,
            }
            row["selection_score_total"] = 0.0
            row["avg_winner_score"] = 0.0
            row["validation_count"] = 0
            row["validated_count"] = 0
            row["validated_rate"] = 0.0
            row["law_candidate_count"] = 0
            row["score_contrib"] = 0.0
            row["validated_contrib"] = 0.0
            row["law_contrib"] = 0.0
            row["tput_contrib"] = 0.0
            row["breach_contrib"] = 0.0
            row["raw_score"] = 0.0
            row["raw_validated"] = 0.0
            row["raw_law"] = 0.0
            row["raw_tput"] = 0.0
            row["raw_breach"] = 0.0
            row["norm_score"] = 0.0
            row["norm_validated"] = 0.0
            row["norm_law"] = 0.0
            row["norm_tput"] = 0.0
            row["norm_breach"] = 0.0
        if exploration_cycles_left > 0:
            exploration_cycles_left -= 1
            if exploration_cycles_left == 0:
                exploration_cooldown_left = max(0, int(exploration_cooldown_cycles))
        elif exploration_cooldown_left > 0:
            exploration_cooldown_left -= 1

        events.append(row)
        _append_jsonl(control_log_path, row)

    phase_counts = {"stable": 0, "cyclic": 0, "collapse": 0}
    for e in events:
        p = str(e.get("phase", ""))
        if p in phase_counts:
            phase_counts[p] += 1
    if _prev_exploration_mode and _current_exploration_duration > 0:
        exploration_durations.append(int(_current_exploration_duration))
    exploration_activation_count = sum(1 for e in events if bool(e.get("exploration_mode", False)))
    exploration_activation_rate = (
        (exploration_activation_count / len(events)) if len(events) > 0 else 0.0
    )
    exploration_intervals: List[int] = []
    for i in range(1, len(exploration_starts)):
        exploration_intervals.append(int(exploration_starts[i] - exploration_starts[i - 1]))

    # Continuous innovation proxy to complement discrete innovation_density.
    var_series = [_safe_float(e.get("branch_score_variance_valid", 0.0), 0.0) for e in events]
    feat_series = [
        _safe_float((e.get("branch_feature_variance", {}) or {}).get("innovation_density", 0.0), 0.0)
        for e in events
    ]
    turn_series = [max(0.0, 1.0 - _safe_float(e.get("winner_stay_rate_lag1", 1.0), 1.0)) for e in events]
    var_lo, var_hi = (min(var_series), max(var_series)) if var_series else (0.0, 0.0)
    feat_lo, feat_hi = (min(feat_series), max(feat_series)) if feat_series else (0.0, 0.0)
    turn_lo, turn_hi = (min(turn_series), max(turn_series)) if turn_series else (0.0, 0.0)
    innovation_scores: List[float] = []
    for i, e in enumerate(events):
        n_var = _norm_minmax(var_series[i], var_lo, var_hi)
        n_feat = _norm_minmax(feat_series[i], feat_lo, feat_hi)
        n_turn = _norm_minmax(turn_series[i], turn_lo, turn_hi)
        score = (0.5 * n_var) + (0.3 * n_feat) + (0.2 * n_turn)
        score = round(max(0.0, min(1.0, score)), 6)
        e["innovation_score"] = score
        innovation_scores.append(score)

    payload = {
        "version": "v0.1",
        "run_started_at": run_started_at,
        "run_finished_at": _now_iso(),
        "kpi": {
            "cycles": len(events),
            "stable_count": phase_counts["stable"],
            "cyclic_count": phase_counts["cyclic"],
            "collapse_count": phase_counts["collapse"],
            "innovation_events": int(sum(1 for e in events if _safe_float(e.get("innovation_density", 0.0), 0.0) > 0.0)),
            "cyclic_events": int(phase_counts["cyclic"]),
            "collapse_events": int(phase_counts["collapse"]),
            "final_migration_rate": round(migration_rate, 6),
            "final_merge_rate": round(merge_rate, 6),
            "avg_innovation_density": round(
                (sum(_safe_float(e.get("innovation_density", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_branch_score_variance": round(
                (sum(_safe_float(e.get("branch_score_variance", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_branch_score_variance_valid": round(
                (sum(_safe_float(e.get("branch_score_variance_valid", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_feature_variance_innovation_density": round(
                (sum(_safe_float((e.get("branch_feature_variance", {}) or {}).get("innovation_density", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_feature_variance_lineage_diversity": round(
                (sum(_safe_float((e.get("branch_feature_variance", {}) or {}).get("lineage_diversity", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_feature_variance_best_selection_score": round(
                (sum(_safe_float((e.get("branch_feature_variance", {}) or {}).get("best_selection_score", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_selection_score_total": round(
                (sum(_safe_float(e.get("selection_score_total", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_score_contrib": round(
                (sum(_safe_float(e.get("score_contrib", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_validated_contrib": round(
                (sum(_safe_float(e.get("validated_contrib", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_law_contrib": round(
                (sum(_safe_float(e.get("law_contrib", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_tput_contrib": round(
                (sum(_safe_float(e.get("tput_contrib", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_breach_contrib": round(
                (sum(_safe_float(e.get("breach_contrib", 0.0), 0.0) for e in events) / len(events)) if events else 0.0,
                6,
            ),
            "avg_innovation_score": round(
                (sum(innovation_scores) / len(innovation_scores)) if innovation_scores else 0.0,
                6,
            ),
            "burst_threshold": 1e-3,
            "burst_count": int(sum(1 for e in events if bool(e.get("burst_flag", False)))),
            "burst_rate": round(
                (sum(1 for e in events if bool(e.get("burst_flag", False))) / len(events)) if events else 0.0,
                6,
            ),
            "avg_winner_score_gap_top1_top2": round(
                (
                    sum(
                        _safe_float((e.get("branch_explorer", {}) or {}).get("score_gap_top1_top2", 0.0), 0.0)
                        for e in events
                    )
                    / len(events)
                )
                if events
                else 0.0,
                6,
            ),
            "avg_branch_score_entropy": round(
                (
                    sum(
                        _safe_float((e.get("branch_explorer", {}) or {}).get("branch_score_entropy", 0.0), 0.0)
                        for e in events
                    )
                    / len(events)
                )
                if events
                else 0.0,
                6,
            ),
            "winner_change_count": int(
                sum(1 for e in events if bool((e.get("branch_explorer", {}) or {}).get("winner_change", False)))
            ),
            "exploration_activation_count": int(exploration_activation_count),
            "exploration_activation_rate": round(exploration_activation_rate, 6),
            "exploration_duration_avg": round(
                (sum(exploration_durations) / len(exploration_durations)) if exploration_durations else 0.0,
                6,
            ),
            "exploration_duration_max": int(max(exploration_durations)) if exploration_durations else 0,
            "exploration_interval_avg": round(
                (sum(exploration_intervals) / len(exploration_intervals)) if exploration_intervals else 0.0,
                6,
            ),
            "exploration_interval_min": int(min(exploration_intervals)) if exploration_intervals else 0,
            "run_wall_time_sec": round(max(0.0, time.perf_counter() - wall_start), 6),
        },
        "config": {
            "rate_delta": float(rate_delta),
            "migration_rate_init": float(migration_rate_init),
            "migration_rate_floor": float(floor),
            "merge_rate_init": float(merge_rate_init),
            "stable_stay_threshold": float(stable_stay_threshold),
            "collapse_score_floor": float(collapse_score_floor),
            "innovation_density_target_low": float(target_low),
            "innovation_density_target_high": float(target_high),
            "diversity_target_low": float(div_low),
            "diversity_target_high": float(div_high),
            "branch_score_variance_target_low": float(var_low),
            "branch_score_variance_target_high": float(var_high),
            "fitness_target_low": float(fit_low),
            "fitness_target_high": float(fit_high),
            "objective_weight_innovation": float(w_innov),
            "objective_weight_diversity": float(w_div),
            "objective_weight_branch_variance": float(w_var),
            "objective_weight_fitness": float(w_fit),
            "branch_explorer_enabled": bool(branch_explorer_enabled),
            "branch_fork_count": int(branch_fork_count),
            "branch_top_k": int(branch_top_k),
            "branch_max_parallel": int(branch_max_parallel),
            "branch_eval_max_branches": int(branch_eval_max_branches),
            "branch_eval_timeout_requested": (
                None if branch_eval_timeout_requested is None else float(branch_eval_timeout_requested)
            ),
            "branch_eval_timeout_sec": float(branch_eval_timeout_sec),
            "branch_ladder_size": int(max(3, int(branch_ladder_size))),
            "branch_variance_scale": float(branch_variance_scale),
            "branch_variance_mode": str(branch_variance_mode or "anti"),
            "branch_ladder_jitter": float(max(0.0, float(branch_ladder_jitter))),
            "branch_ladder_shape_jitter": float(max(0.0, float(branch_ladder_shape_jitter))),
            "branch_ladder_scale_min": float(max(0.0, float(branch_ladder_scale_min))),
            "branch_ladder_scale_max": float(max(0.0, float(branch_ladder_scale_max))),
            "branch_selection_temperature": float(max(0.0, float(branch_selection_temperature))),
            "fast_eval": bool(fast_eval),
            "exploration_trigger_enabled": bool(exploration_trigger_enabled),
            "exploration_trigger_zero_innovation_cycles": int(max(1, int(exploration_trigger_zero_innovation_cycles))),
            "exploration_boost_cycles": int(max(1, int(exploration_boost_cycles))),
            "exploration_cooldown_cycles": int(max(0, int(exploration_cooldown_cycles))),
            "exploration_selection_temperature": float(max(0.0, float(exploration_selection_temperature))),
            "exploration_decay_enabled": bool(exploration_decay_enabled),
            "exploration_decay_factor": float(max(0.0, float(exploration_decay_factor))),
            "exploration_decay_min_temperature": float(max(0.0, float(exploration_decay_min_temperature))),
            "sandbox_breaker_enabled": bool(sandbox_breaker_enabled),
            "sandbox_breaker_config_path": str(sandbox_breaker_config_path),
            "sandbox_breaker_seed": int(sandbox_breaker_seed),
            "sandbox_breaker_score_blend_alpha": float(sandbox_breaker_score_blend_alpha),
            "sandbox_breaker_migration_rate": float(sandbox_breaker_migration_rate),
            "sandbox_breaker_max_destructions_per_cycle": int(sandbox_breaker_max_destructions_per_cycle),
            "sandbox_breaker_post_switch_settling_cycles": int(sandbox_breaker_post_switch_settling_cycles),
            "sandbox_breaker_post_switch_destruction_scale": float(sandbox_breaker_post_switch_destruction_scale),
            "sandbox_breaker_post_switch_migration_scale": float(sandbox_breaker_post_switch_migration_scale),
            "sandbox_breaker_post_switch_refinement_cycles": int(sandbox_breaker_post_switch_refinement_cycles),
            "sandbox_breaker_post_switch_refinement_mutation_scale": float(
                sandbox_breaker_post_switch_refinement_mutation_scale
            ),
            "sandbox_breaker_post_switch_refinement_branch_bonus": int(
                sandbox_breaker_post_switch_refinement_branch_bonus
            ),
            "sandbox_breaker_post_switch_threshold_break_bias_cycles": int(
                sandbox_breaker_post_switch_threshold_break_bias_cycles
            ),
            "sandbox_breaker_post_switch_threshold_break_score_bonus": float(
                sandbox_breaker_post_switch_threshold_break_score_bonus
            ),
            "sandbox_breaker_event_log_jsonl": str(sandbox_breaker_event_log_jsonl),
            "branch_output_root_dir": str(branch_output_root_dir),
            "civilization_count": int(civilization_count),
            "environment_count": int(environment_count),
            "generations": int(generations),
        },
        "events": events,
        "exploration_stats": {
            "starts": exploration_starts,
            "durations": exploration_durations,
            "intervals": exploration_intervals,
        },
        "control_event_log_jsonl": str(control_log_path),
        "final_state_id": current_state_id,
        "in_memory_state_stats": store.stats(),
    }
    summary_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Run adaptive civilization control loop v0.1")
    p.add_argument("--cycles", type=int, default=10)
    p.add_argument("--migration-rate-init", type=float, default=0.05)
    p.add_argument("--migration-rate-floor", type=float, default=0.0)
    p.add_argument("--merge-rate-init", type=float, default=0.05)
    p.add_argument("--rate-delta", type=float, default=0.01)
    p.add_argument("--civilization-count", type=int, default=6)
    p.add_argument("--max-parallel", type=int, default=3)
    p.add_argument("--generations", type=int, default=8)
    p.add_argument("--mutation-rate", type=float, default=0.10)
    p.add_argument("--environment-count", type=int, default=3)
    p.add_argument("--stable-stay-threshold", type=float, default=0.75)
    p.add_argument("--collapse-score-floor", type=float, default=0.20)
    p.add_argument("--innovation-density-target-low", type=float, default=0.0)
    p.add_argument("--innovation-density-target-high", type=float, default=1.0)
    p.add_argument("--diversity-target-low", type=float, default=0.0)
    p.add_argument("--diversity-target-high", type=float, default=1.0)
    p.add_argument("--branch-score-variance-target-low", type=float, default=0.0)
    p.add_argument("--branch-score-variance-target-high", type=float, default=1.0)
    p.add_argument("--fitness-target-low", type=float, default=0.0)
    p.add_argument("--fitness-target-high", type=float, default=1.0)
    p.add_argument("--objective-weight-innovation", type=float, default=0.40)
    p.add_argument("--objective-weight-diversity", type=float, default=0.30)
    p.add_argument("--objective-weight-branch-variance", type=float, default=0.0)
    p.add_argument("--objective-weight-fitness", type=float, default=0.30)
    p.add_argument("--branch-explorer-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--branch-fork-count", type=int, default=10)
    p.add_argument("--branch-top-k", type=int, default=3)
    p.add_argument("--branch-max-parallel", type=int, default=5)
    p.add_argument("--branch-eval-max-branches", type=int, default=0)
    p.add_argument("--branch-eval-timeout-sec", type=float, default=0.0)
    p.add_argument("--branch-ladder-size", type=int, default=5)
    p.add_argument("--branch-variance-scale", type=float, default=1.0)
    p.add_argument("--branch-variance-mode", choices=["anti", "mixed"], default="anti")
    p.add_argument("--branch-ladder-jitter", type=float, default=0.0)
    p.add_argument("--branch-ladder-shape-jitter", type=float, default=0.0)
    p.add_argument("--branch-ladder-scale-min", type=float, default=1.0)
    p.add_argument("--branch-ladder-scale-max", type=float, default=1.0)
    p.add_argument("--branch-selection-temperature", type=float, default=0.0)
    p.add_argument("--fast-eval", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--branch-eval-timeout-requested", type=float, default=None)
    p.add_argument("--exploration-trigger-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--exploration-trigger-zero-innovation-cycles", type=int, default=3)
    p.add_argument("--exploration-boost-cycles", type=int, default=2)
    p.add_argument("--exploration-cooldown-cycles", type=int, default=0)
    p.add_argument("--exploration-selection-temperature", type=float, default=0.8)
    p.add_argument("--exploration-decay-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--exploration-decay-factor", type=float, default=0.7)
    p.add_argument("--exploration-decay-min-temperature", type=float, default=0.3)
    p.add_argument("--sandbox-breaker-enabled", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument(
        "--sandbox-breaker-config-path",
        default="no_stall/research/sandbox_breaker/sandbox_config_v01.json",
    )
    p.add_argument("--sandbox-breaker-seed", type=int, default=7)
    p.add_argument("--sandbox-breaker-score-blend-alpha", type=float, default=0.25)
    p.add_argument("--sandbox-breaker-migration-rate", type=float, default=0.20)
    p.add_argument("--sandbox-breaker-max-destructions-per-cycle", type=int, default=2)
    p.add_argument("--sandbox-breaker-post-switch-settling-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-destruction-scale", type=float, default=0.30)
    p.add_argument("--sandbox-breaker-post-switch-migration-scale", type=float, default=0.50)
    p.add_argument("--sandbox-breaker-post-switch-refinement-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-refinement-mutation-scale", type=float, default=0.50)
    p.add_argument("--sandbox-breaker-post-switch-refinement-branch-bonus", type=int, default=1)
    p.add_argument("--sandbox-breaker-post-switch-threshold-break-bias-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-threshold-break-score-bonus", type=float, default=0.0)
    p.add_argument("--sandbox-breaker-event-log-jsonl", default="no_stall/research/sandbox_breaker_event_log_v01.jsonl")
    p.add_argument("--branch-output-root-dir", default="no_stall/research/branch_explorer_adaptive_v01")
    p.add_argument("--output-root-dir", default="no_stall/research/adaptive_civilization_v01")
    p.add_argument("--control-event-log-jsonl", default="no_stall/research/control_event_log_v01.jsonl")
    p.add_argument("--output-summary-json", default="no_stall/research/adaptive_civilization_summary_v01.json")
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = run_adaptive_civilization_v01(
        cycles=args.cycles,
        migration_rate_init=args.migration_rate_init,
        migration_rate_floor=args.migration_rate_floor,
        merge_rate_init=args.merge_rate_init,
        rate_delta=args.rate_delta,
        civilization_count=args.civilization_count,
        max_parallel=args.max_parallel,
        generations=args.generations,
        mutation_rate=args.mutation_rate,
        environment_count=args.environment_count,
        stable_stay_threshold=args.stable_stay_threshold,
        collapse_score_floor=args.collapse_score_floor,
        innovation_density_target_low=args.innovation_density_target_low,
        innovation_density_target_high=args.innovation_density_target_high,
        diversity_target_low=args.diversity_target_low,
        diversity_target_high=args.diversity_target_high,
        branch_score_variance_target_low=args.branch_score_variance_target_low,
        branch_score_variance_target_high=args.branch_score_variance_target_high,
        fitness_target_low=args.fitness_target_low,
        fitness_target_high=args.fitness_target_high,
        objective_weight_innovation=args.objective_weight_innovation,
        objective_weight_diversity=args.objective_weight_diversity,
        objective_weight_branch_variance=args.objective_weight_branch_variance,
        objective_weight_fitness=args.objective_weight_fitness,
        branch_explorer_enabled=bool(args.branch_explorer_enabled),
        branch_fork_count=args.branch_fork_count,
        branch_top_k=args.branch_top_k,
        branch_max_parallel=args.branch_max_parallel,
        branch_eval_max_branches=args.branch_eval_max_branches,
        branch_eval_timeout_sec=args.branch_eval_timeout_sec,
        branch_ladder_size=args.branch_ladder_size,
        branch_variance_scale=args.branch_variance_scale,
        branch_variance_mode=args.branch_variance_mode,
        branch_ladder_jitter=args.branch_ladder_jitter,
        branch_ladder_shape_jitter=args.branch_ladder_shape_jitter,
        branch_ladder_scale_min=args.branch_ladder_scale_min,
        branch_ladder_scale_max=args.branch_ladder_scale_max,
        branch_selection_temperature=args.branch_selection_temperature,
        fast_eval=bool(args.fast_eval),
        branch_eval_timeout_requested=args.branch_eval_timeout_requested,
        exploration_trigger_enabled=bool(args.exploration_trigger_enabled),
        exploration_trigger_zero_innovation_cycles=args.exploration_trigger_zero_innovation_cycles,
        exploration_boost_cycles=args.exploration_boost_cycles,
        exploration_cooldown_cycles=args.exploration_cooldown_cycles,
        exploration_selection_temperature=args.exploration_selection_temperature,
        exploration_decay_enabled=bool(args.exploration_decay_enabled),
        exploration_decay_factor=args.exploration_decay_factor,
        exploration_decay_min_temperature=args.exploration_decay_min_temperature,
        sandbox_breaker_enabled=bool(args.sandbox_breaker_enabled),
        sandbox_breaker_config_path=args.sandbox_breaker_config_path,
        sandbox_breaker_seed=args.sandbox_breaker_seed,
        sandbox_breaker_score_blend_alpha=args.sandbox_breaker_score_blend_alpha,
        sandbox_breaker_migration_rate=args.sandbox_breaker_migration_rate,
        sandbox_breaker_max_destructions_per_cycle=args.sandbox_breaker_max_destructions_per_cycle,
        sandbox_breaker_post_switch_settling_cycles=args.sandbox_breaker_post_switch_settling_cycles,
        sandbox_breaker_post_switch_destruction_scale=args.sandbox_breaker_post_switch_destruction_scale,
        sandbox_breaker_post_switch_migration_scale=args.sandbox_breaker_post_switch_migration_scale,
        sandbox_breaker_post_switch_refinement_cycles=args.sandbox_breaker_post_switch_refinement_cycles,
        sandbox_breaker_post_switch_refinement_mutation_scale=args.sandbox_breaker_post_switch_refinement_mutation_scale,
        sandbox_breaker_post_switch_refinement_branch_bonus=args.sandbox_breaker_post_switch_refinement_branch_bonus,
        sandbox_breaker_post_switch_threshold_break_bias_cycles=args.sandbox_breaker_post_switch_threshold_break_bias_cycles,
        sandbox_breaker_post_switch_threshold_break_score_bonus=args.sandbox_breaker_post_switch_threshold_break_score_bonus,
        sandbox_breaker_event_log_jsonl=args.sandbox_breaker_event_log_jsonl,
        branch_output_root_dir=args.branch_output_root_dir,
        output_root_dir=args.output_root_dir,
        control_event_log_jsonl=args.control_event_log_jsonl,
        output_summary_json=args.output_summary_json,
    )
    print(json.dumps(payload.get("kpi", {}), ensure_ascii=False))


if __name__ == "__main__":
    main()
