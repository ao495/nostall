from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path
from typing import Any, Dict, List, Sequence

from ..civilization.parallel_civilization_runner_v01 import run_parallel_civilizations_v01


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _mean(values: Sequence[float]) -> float:
    if not values:
        return 0.0
    return float(sum(values) / len(values))


def _stdev(values: Sequence[float]) -> float:
    if len(values) < 2:
        return 0.0
    return float(statistics.pstdev(values))


def _parse_seeds(seed_count: int, base_seed: int, seed_list: str) -> List[int]:
    if str(seed_list).strip():
        out: List[int] = []
        for s in str(seed_list).split(","):
            s = s.strip()
            if not s:
                continue
            out.append(int(s))
        if out:
            return out
    return [int(base_seed) + i for i in range(max(1, int(seed_count)))]


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = [
        "mode",
        "seed",
        "cycles",
        "best_score",
        "law_count",
        "exploration_entropy",
        "migration_count",
        "destruction_rate",
        "jump_event_count",
        "jump_frequency",
        "micro_jump_count",
        "micro_jump_frequency",
        "micro_jump_mean_gain",
        "sandbox_dominance",
        "summary_json",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in keys})


def _summarize_by_mode(rows: List[Dict[str, Any]], mode: str) -> Dict[str, Any]:
    mrows = [r for r in rows if str(r.get("mode", "")) == mode]
    best_scores = [_safe_float(r.get("best_score", 0.0), 0.0) for r in mrows]
    laws = [_safe_float(r.get("law_count", 0.0), 0.0) for r in mrows]
    ent = [_safe_float(r.get("exploration_entropy", 0.0), 0.0) for r in mrows]
    mig = [_safe_float(r.get("migration_count", 0.0), 0.0) for r in mrows]
    des = [_safe_float(r.get("destruction_rate", 0.0), 0.0) for r in mrows]
    jumps = [_safe_float(r.get("jump_event_count", 0.0), 0.0) for r in mrows]
    jump_freqs = [_safe_float(r.get("jump_frequency", 0.0), 0.0) for r in mrows]
    micro_jumps = [_safe_float(r.get("micro_jump_count", 0.0), 0.0) for r in mrows]
    micro_jump_freqs = [_safe_float(r.get("micro_jump_frequency", 0.0), 0.0) for r in mrows]
    micro_jump_gains = [_safe_float(r.get("micro_jump_mean_gain", 0.0), 0.0) for r in mrows]
    return {
        "mode": mode,
        "run_count": len(mrows),
        "best_score_mean": round(_mean(best_scores), 6),
        "best_score_std": round(_stdev(best_scores), 6),
        "law_count_mean": round(_mean(laws), 6),
        "exploration_entropy_mean": round(_mean(ent), 6),
        "migration_count_mean": round(_mean(mig), 6),
        "destruction_rate_mean": round(_mean(des), 6),
        "jump_event_count_mean": round(_mean(jumps), 6),
        "jump_frequency_mean": round(_mean(jump_freqs), 6),
        "micro_jump_count_mean": round(_mean(micro_jumps), 6),
        "micro_jump_frequency_mean": round(_mean(micro_jump_freqs), 6),
        "micro_jump_mean_gain": round(_mean(micro_jump_gains), 6),
    }


def _build_generation_series(summary: Dict[str, Any], cycles: int) -> List[Dict[str, Any]]:
    comp = summary.get("generation_competition", [])
    if not isinstance(comp, list):
        comp = []
    sb = summary.get("sandbox_breaker", {})
    if not isinstance(sb, dict):
        sb = {}
    sb_gens = sb.get("generations", [])
    if not isinstance(sb_gens, list):
        sb_gens = []

    score_by_gen: Dict[int, float] = {}
    for row in comp:
        if not isinstance(row, dict):
            continue
        gen = int(_safe_float(row.get("generation", 0), 0.0))
        if gen <= 0:
            continue
        score_by_gen[gen] = _safe_float(row.get("winner_selection_score", 0.0), 0.0)

    sb_by_gen: Dict[int, Dict[str, Any]] = {}
    for row in sb_gens:
        if not isinstance(row, dict):
            continue
        gen = int(_safe_float(row.get("generation", 0), 0.0))
        if gen <= 0:
            continue
        sb_by_gen[gen] = row

    out: List[Dict[str, Any]] = []
    for gen in range(1, max(1, int(cycles)) + 1):
        sb_row = sb_by_gen.get(gen, {})
        out.append(
            {
                "generation": gen,
                "best_score": _safe_float(score_by_gen.get(gen, 0.0), 0.0),
                "exploration_entropy": _safe_float(sb_row.get("exploration_entropy", 0.0), 0.0),
                "destruction_count_cycle": int(_safe_float(sb_row.get("destruction_count_cycle", 0.0), 0.0)),
                "sandbox_dominance": str(sb_row.get("sandbox_dominance", "")),
            }
        )
    return out


def _detect_jump_events(
    *,
    series: List[Dict[str, Any]],
    jump_threshold: float,
) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    if len(series) < 3:
        return events
    for idx in range(1, len(series) - 1):
        prev_row = series[idx - 1]
        row = series[idx]
        next_row = series[idx + 1]
        if int(row.get("destruction_count_cycle", 0)) <= 0:
            continue
        pre_score = _safe_float(prev_row.get("best_score", 0.0), 0.0)
        post_score = _safe_float(next_row.get("best_score", 0.0), 0.0)
        jump_mag = post_score - pre_score
        if jump_mag <= float(jump_threshold):
            continue
        pre_entropy = _safe_float(prev_row.get("exploration_entropy", 0.0), 0.0)
        post_entropy = _safe_float(next_row.get("exploration_entropy", 0.0), 0.0)
        ent_hist = [_safe_float(r.get("exploration_entropy", 0.0), 0.0) for r in series[:idx]]
        ent_mean = _mean(ent_hist) if ent_hist else pre_entropy
        if not (pre_entropy <= ent_mean and post_entropy > pre_entropy):
            continue
        events.append(
            {
                "cycle": int(row.get("generation", 0)),
                "jump_magnitude": round(jump_mag, 6),
                "sandbox": str(row.get("sandbox_dominance", "")),
                "pre_entropy": round(pre_entropy, 6),
                "post_entropy": round(post_entropy, 6),
                "destruction_count": int(row.get("destruction_count_cycle", 0)),
            }
        )
    return events


def _detect_micro_jump_events(
    *,
    series: List[Dict[str, Any]],
    micro_jump_threshold: float,
) -> List[Dict[str, Any]]:
    events: List[Dict[str, Any]] = []
    if len(series) < 2:
        return events
    for idx in range(1, len(series)):
        prev_row = series[idx - 1]
        row = series[idx]
        gain = _safe_float(row.get("best_score", 0.0), 0.0) - _safe_float(prev_row.get("best_score", 0.0), 0.0)
        if gain <= float(micro_jump_threshold):
            continue
        prev_sid = str(prev_row.get("sandbox_dominance", "")).strip()
        sid = str(row.get("sandbox_dominance", "")).strip()
        has_regime_signal = (
            int(prev_row.get("destruction_count_cycle", 0)) > 0
            or int(row.get("destruction_count_cycle", 0)) > 0
            or (prev_sid and sid and prev_sid != sid)
        )
        if not has_regime_signal:
            continue
        events.append(
            {
                "cycle": int(row.get("generation", 0)),
                "gain": round(gain, 6),
                "sandbox": sid,
                "entropy": round(_safe_float(row.get("exploration_entropy", 0.0), 0.0), 6),
                "after_destruction": bool(
                    int(prev_row.get("destruction_count_cycle", 0)) > 0
                    or int(row.get("destruction_count_cycle", 0)) > 0
                ),
                "after_dominance_change": bool(prev_sid and sid and prev_sid != sid),
            }
        )
    return events


def run_sandbox_breaker_benchmark_v01(
    *,
    output_dir: str = "no_stall/research/sandbox_breaker/benchmarks/benchmark_v01",
    cycles: int = 30,
    seed_count: int = 5,
    base_seed: int = 1,
    seed_list: str = "",
    civilization_count: int = 5,
    max_parallel: int = 3,
    max_cycles: int = 1,
    sandbox_breaker_config_path: str = "no_stall/research/sandbox_breaker/sandbox_config_v01.json",
    sandbox_breaker_score_blend_alpha: float = 0.25,
    sandbox_breaker_migration_rate: float = 0.20,
    sandbox_breaker_max_destructions_per_cycle: int = 2,
    sandbox_breaker_post_switch_settling_cycles: int = 2,
    sandbox_breaker_post_switch_destruction_scale: float = 0.30,
    sandbox_breaker_post_switch_migration_scale: float = 0.50,
    sandbox_breaker_post_switch_refinement_cycles: int = 0,
    sandbox_breaker_post_switch_refinement_mutation_scale: float = 0.50,
    sandbox_breaker_post_switch_refinement_branch_bonus: int = 1,
    sandbox_breaker_post_switch_threshold_break_bias_cycles: int = 0,
    sandbox_breaker_post_switch_threshold_break_score_bonus: float = 0.0,
    jump_threshold: float = 0.05,
    micro_jump_threshold: float = 0.001,
    workers: int = 5,
    top_k: int = 5,
    branch_run_limit: int = 0,
    branch_time_limit_sec: float = 0.0,
    fast_benchmark: bool = False,
    ultra_fast: bool = False,
) -> Dict[str, Any]:
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    seeds = _parse_seeds(seed_count=seed_count, base_seed=base_seed, seed_list=seed_list)
    all_rows: List[Dict[str, Any]] = []
    all_jump_events: List[Dict[str, Any]] = []
    effective_civilization_count = max(1, int(civilization_count))
    effective_max_parallel = max(1, int(max_parallel))
    effective_workers = max(1, int(workers))
    effective_top_k = max(1, int(top_k))
    effective_branch_run_limit = max(0, int(branch_run_limit))
    effective_branch_time_limit_sec = max(0.0, float(branch_time_limit_sec))
    if bool(ultra_fast):
        effective_civilization_count = min(effective_civilization_count, 3)
        effective_max_parallel = 1
        effective_workers = 1
        effective_top_k = min(effective_top_k, 2)
        effective_branch_run_limit = 1
        effective_branch_time_limit_sec = 3.0
    elif bool(fast_benchmark):
        effective_civilization_count = min(effective_civilization_count, 3)
        effective_max_parallel = 1
        effective_workers = 1
        effective_top_k = min(effective_top_k, 2)
        effective_branch_run_limit = 2 if effective_branch_run_limit <= 0 else min(effective_branch_run_limit, 2)
        effective_branch_time_limit_sec = 5.0 if effective_branch_time_limit_sec <= 0.0 else min(
            effective_branch_time_limit_sec, 5.0
        )

    for mode in ("baseline", "sandbox_breaker"):
        enabled = mode == "sandbox_breaker"
        for seed in seeds:
            run_dir = out_root / mode / f"seed_{int(seed):03d}"
            summary = run_parallel_civilizations_v01(
                civilization_count=effective_civilization_count,
                max_parallel=effective_max_parallel,
                generations=max(1, int(cycles)),
                mutation_enabled=True,
                mutation_rate=0.10,
                base_output_dir=str(run_dir / "parallel_runs_v01"),
                multi_civ_summary_json=str(run_dir / "multi_civ_summary_v01.json"),
                multi_civ_history_jsonl=str(run_dir / "multi_civ_history_v01.jsonl"),
                dashboard_html=str(run_dir / "parallel_civilizations_dashboard_v01.html"),
                dashboard_json=str(run_dir / "parallel_civilizations_dashboard_v01.json"),
                max_cycles=max(1, int(max_cycles)),
                workers=effective_workers,
                top_k=effective_top_k,
                branch_run_limit=effective_branch_run_limit,
                branch_time_limit_sec=effective_branch_time_limit_sec,
                sandbox_breaker_enabled=bool(enabled),
                sandbox_breaker_config_path=str(sandbox_breaker_config_path),
                sandbox_breaker_seed=int(seed),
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
                sandbox_breaker_post_switch_refinement_branch_bonus=int(
                    sandbox_breaker_post_switch_refinement_branch_bonus
                ),
                sandbox_breaker_post_switch_threshold_break_bias_cycles=int(
                    sandbox_breaker_post_switch_threshold_break_bias_cycles
                ),
                sandbox_breaker_post_switch_threshold_break_score_bonus=float(
                    sandbox_breaker_post_switch_threshold_break_score_bonus
                ),
                sandbox_breaker_event_log_jsonl=str(run_dir / "sandbox_breaker_event_log_v01.jsonl"),
            )

            civ_rows = summary.get("civilizations", [])
            if not isinstance(civ_rows, list):
                civ_rows = []
            law_count = int(sum(int(_safe_float(r.get("law_candidate_count", 0), 0.0)) for r in civ_rows))
            sb = summary.get("sandbox_breaker", {}) if isinstance(summary.get("sandbox_breaker", {}), dict) else {}
            series = _build_generation_series(summary, int(cycles))
            jump_events = _detect_jump_events(series=series, jump_threshold=float(jump_threshold))
            micro_jump_events = _detect_micro_jump_events(
                series=series,
                micro_jump_threshold=float(micro_jump_threshold),
            )
            jump_file = run_dir / "jump_events_v01.json"
            _write_json(
                jump_file,
                {
                    "mode": mode,
                    "seed": int(seed),
                    "jump_threshold": float(jump_threshold),
                    "micro_jump_threshold": float(micro_jump_threshold),
                    "events": jump_events,
                    "micro_events": micro_jump_events,
                },
            )
            for ev in jump_events:
                all_jump_events.append(
                    {
                        "mode": mode,
                        "seed": int(seed),
                        **ev,
                    }
                )
            micro_jump_gains = [_safe_float(ev.get("gain", 0.0), 0.0) for ev in micro_jump_events]
            all_rows.append(
                {
                    "mode": mode,
                    "seed": int(seed),
                    "cycles": int(cycles),
                    "best_score": round(_safe_float(summary.get("kpi", {}).get("best_selection_score", 0.0), 0.0), 6),
                    "law_count": law_count,
                    "exploration_entropy": round(_safe_float(sb.get("avg_exploration_entropy", 0.0), 0.0), 6),
                    "migration_count": int(_safe_float(sb.get("total_migration_count", 0.0), 0.0)),
                    "destruction_rate": round(_safe_float(sb.get("destruction_rate", 0.0), 0.0), 6),
                    "jump_event_count": int(len(jump_events)),
                    "jump_frequency": round(len(jump_events) / float(max(1, int(cycles))), 6),
                    "micro_jump_count": int(len(micro_jump_events)),
                    "micro_jump_frequency": round(len(micro_jump_events) / float(max(1, int(cycles))), 6),
                    "micro_jump_mean_gain": round(_mean(micro_jump_gains), 6),
                    "sandbox_dominance": str(sb.get("sandbox_dominance", "")),
                    "summary_json": str(run_dir / "multi_civ_summary_v01.json"),
                }
            )

    baseline = _summarize_by_mode(all_rows, "baseline")
    breaker = _summarize_by_mode(all_rows, "sandbox_breaker")
    comparison = {
        "best_score_mean_delta": round(
            _safe_float(breaker.get("best_score_mean", 0.0), 0.0) - _safe_float(baseline.get("best_score_mean", 0.0), 0.0),
            6,
        ),
        "law_count_mean_delta": round(
            _safe_float(breaker.get("law_count_mean", 0.0), 0.0) - _safe_float(baseline.get("law_count_mean", 0.0), 0.0),
            6,
        ),
        "exploration_entropy_mean_delta": round(
            _safe_float(breaker.get("exploration_entropy_mean", 0.0), 0.0)
            - _safe_float(baseline.get("exploration_entropy_mean", 0.0), 0.0),
            6,
        ),
        "migration_count_mean_delta": round(
            _safe_float(breaker.get("migration_count_mean", 0.0), 0.0)
            - _safe_float(baseline.get("migration_count_mean", 0.0), 0.0),
            6,
        ),
        "destruction_rate_mean_delta": round(
            _safe_float(breaker.get("destruction_rate_mean", 0.0), 0.0)
            - _safe_float(baseline.get("destruction_rate_mean", 0.0), 0.0),
            6,
        ),
        "jump_event_count_mean_delta": round(
            _safe_float(breaker.get("jump_event_count_mean", 0.0), 0.0)
            - _safe_float(baseline.get("jump_event_count_mean", 0.0), 0.0),
            6,
        ),
        "jump_frequency_mean_delta": round(
            _safe_float(breaker.get("jump_frequency_mean", 0.0), 0.0)
            - _safe_float(baseline.get("jump_frequency_mean", 0.0), 0.0),
            6,
        ),
        "micro_jump_count_mean_delta": round(
            _safe_float(breaker.get("micro_jump_count_mean", 0.0), 0.0)
            - _safe_float(baseline.get("micro_jump_count_mean", 0.0), 0.0),
            6,
        ),
        "micro_jump_frequency_mean_delta": round(
            _safe_float(breaker.get("micro_jump_frequency_mean", 0.0), 0.0)
            - _safe_float(baseline.get("micro_jump_frequency_mean", 0.0), 0.0),
            6,
        ),
        "micro_jump_mean_gain_delta": round(
            _safe_float(breaker.get("micro_jump_mean_gain", 0.0), 0.0)
            - _safe_float(baseline.get("micro_jump_mean_gain", 0.0), 0.0),
            6,
        ),
    }
    summary_payload = {
        "version": "v0.1",
        "config": {
            "cycles": int(cycles),
            "seeds": seeds,
            "civilization_count": int(civilization_count),
            "max_parallel": int(max_parallel),
            "max_cycles": int(max_cycles),
            "workers": int(workers),
            "top_k": int(top_k),
            "branch_run_limit": int(branch_run_limit),
            "branch_time_limit_sec": float(branch_time_limit_sec),
            "fast_benchmark": bool(fast_benchmark),
            "ultra_fast": bool(ultra_fast),
            "effective_civilization_count": int(effective_civilization_count),
            "effective_max_parallel": int(effective_max_parallel),
            "effective_workers": int(effective_workers),
            "effective_top_k": int(effective_top_k),
            "effective_branch_run_limit": int(effective_branch_run_limit),
            "effective_branch_time_limit_sec": float(effective_branch_time_limit_sec),
            "sandbox_breaker_config_path": str(sandbox_breaker_config_path),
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
            "jump_threshold": float(jump_threshold),
            "micro_jump_threshold": float(micro_jump_threshold),
        },
        "by_mode": {
            "baseline": baseline,
            "sandbox_breaker": breaker,
        },
        "comparison": comparison,
        "rows": all_rows,
        "jump_events": all_jump_events,
        "artifacts": {
            "benchmark_summary_json": str((out_root / "benchmark_summary.json").as_posix()),
            "benchmark_table_csv": str((out_root / "benchmark_table.csv").as_posix()),
            "jump_events_json": str((out_root / "jump_events.json").as_posix()),
        },
    }
    _write_json(out_root / "benchmark_summary.json", summary_payload)
    _write_csv(out_root / "benchmark_table.csv", all_rows)
    _write_json(out_root / "jump_events.json", {"events": all_jump_events})
    return summary_payload


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Benchmark baseline vs sandbox breaker")
    p.add_argument("--output-dir", default="no_stall/research/sandbox_breaker/benchmarks/benchmark_v01")
    p.add_argument("--cycles", type=int, default=30)
    p.add_argument("--seed-count", type=int, default=5)
    p.add_argument("--base-seed", type=int, default=1)
    p.add_argument("--seed-list", default="")
    p.add_argument("--civilization-count", type=int, default=5)
    p.add_argument("--max-parallel", type=int, default=3)
    p.add_argument("--max-cycles", type=int, default=1)
    p.add_argument("--sandbox-breaker-config-path", default="no_stall/research/sandbox_breaker/sandbox_config_v01.json")
    p.add_argument("--sandbox-breaker-score-blend-alpha", type=float, default=0.25)
    p.add_argument("--sandbox-breaker-migration-rate", type=float, default=0.20)
    p.add_argument("--sandbox-breaker-max-destructions-per-cycle", type=int, default=2)
    p.add_argument("--sandbox-breaker-post-switch-settling-cycles", type=int, default=2)
    p.add_argument("--sandbox-breaker-post-switch-destruction-scale", type=float, default=0.30)
    p.add_argument("--sandbox-breaker-post-switch-migration-scale", type=float, default=0.50)
    p.add_argument("--sandbox-breaker-post-switch-refinement-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-refinement-mutation-scale", type=float, default=0.50)
    p.add_argument("--sandbox-breaker-post-switch-refinement-branch-bonus", type=int, default=1)
    p.add_argument("--sandbox-breaker-post-switch-threshold-break-bias-cycles", type=int, default=0)
    p.add_argument("--sandbox-breaker-post-switch-threshold-break-score-bonus", type=float, default=0.0)
    p.add_argument("--jump-threshold", type=float, default=0.05)
    p.add_argument("--micro-jump-threshold", type=float, default=0.001)
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--top-k", type=int, default=5)
    p.add_argument("--branch-run-limit", type=int, default=0)
    p.add_argument("--branch-time-limit-sec", type=float, default=0.0)
    p.add_argument("--fast-benchmark", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--ultra-fast", action=argparse.BooleanOptionalAction, default=False)
    return p


def main() -> None:
    args = _build_parser().parse_args()
    payload = run_sandbox_breaker_benchmark_v01(
        output_dir=args.output_dir,
        cycles=args.cycles,
        seed_count=args.seed_count,
        base_seed=args.base_seed,
        seed_list=args.seed_list,
        civilization_count=args.civilization_count,
        max_parallel=args.max_parallel,
        max_cycles=args.max_cycles,
        sandbox_breaker_config_path=args.sandbox_breaker_config_path,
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
        jump_threshold=args.jump_threshold,
        micro_jump_threshold=args.micro_jump_threshold,
        workers=args.workers,
        top_k=args.top_k,
        branch_run_limit=args.branch_run_limit,
        branch_time_limit_sec=args.branch_time_limit_sec,
        fast_benchmark=bool(args.fast_benchmark),
        ultra_fast=bool(args.ultra_fast),
    )
    print(json.dumps(payload.get("comparison", {}), ensure_ascii=False))


if __name__ == "__main__":
    main()
