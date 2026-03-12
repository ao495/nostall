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
    return {
        "mode": mode,
        "run_count": len(mrows),
        "best_score_mean": round(_mean(best_scores), 6),
        "best_score_std": round(_stdev(best_scores), 6),
        "law_count_mean": round(_mean(laws), 6),
        "exploration_entropy_mean": round(_mean(ent), 6),
        "migration_count_mean": round(_mean(mig), 6),
        "destruction_rate_mean": round(_mean(des), 6),
    }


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
) -> Dict[str, Any]:
    out_root = Path(output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    seeds = _parse_seeds(seed_count=seed_count, base_seed=base_seed, seed_list=seed_list)
    all_rows: List[Dict[str, Any]] = []

    for mode in ("baseline", "sandbox_breaker"):
        enabled = mode == "sandbox_breaker"
        for seed in seeds:
            run_dir = out_root / mode / f"seed_{int(seed):03d}"
            summary = run_parallel_civilizations_v01(
                civilization_count=max(1, int(civilization_count)),
                max_parallel=max(1, int(max_parallel)),
                generations=max(1, int(cycles)),
                mutation_enabled=True,
                mutation_rate=0.10,
                base_output_dir=str(run_dir / "parallel_runs_v01"),
                multi_civ_summary_json=str(run_dir / "multi_civ_summary_v01.json"),
                multi_civ_history_jsonl=str(run_dir / "multi_civ_history_v01.jsonl"),
                dashboard_html=str(run_dir / "parallel_civilizations_dashboard_v01.html"),
                dashboard_json=str(run_dir / "parallel_civilizations_dashboard_v01.json"),
                max_cycles=max(1, int(max_cycles)),
                sandbox_breaker_enabled=bool(enabled),
                sandbox_breaker_config_path=str(sandbox_breaker_config_path),
                sandbox_breaker_seed=int(seed),
                sandbox_breaker_score_blend_alpha=float(sandbox_breaker_score_blend_alpha),
                sandbox_breaker_migration_rate=float(sandbox_breaker_migration_rate),
                sandbox_breaker_max_destructions_per_cycle=int(sandbox_breaker_max_destructions_per_cycle),
                sandbox_breaker_event_log_jsonl=str(run_dir / "sandbox_breaker_event_log_v01.jsonl"),
            )

            civ_rows = summary.get("civilizations", [])
            if not isinstance(civ_rows, list):
                civ_rows = []
            law_count = int(sum(int(_safe_float(r.get("law_candidate_count", 0), 0.0)) for r in civ_rows))
            sb = summary.get("sandbox_breaker", {}) if isinstance(summary.get("sandbox_breaker", {}), dict) else {}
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
    }
    summary_payload = {
        "version": "v0.1",
        "config": {
            "cycles": int(cycles),
            "seeds": seeds,
            "civilization_count": int(civilization_count),
            "max_parallel": int(max_parallel),
            "max_cycles": int(max_cycles),
            "sandbox_breaker_config_path": str(sandbox_breaker_config_path),
            "sandbox_breaker_score_blend_alpha": float(sandbox_breaker_score_blend_alpha),
            "sandbox_breaker_migration_rate": float(sandbox_breaker_migration_rate),
            "sandbox_breaker_max_destructions_per_cycle": int(sandbox_breaker_max_destructions_per_cycle),
        },
        "by_mode": {
            "baseline": baseline,
            "sandbox_breaker": breaker,
        },
        "comparison": comparison,
        "rows": all_rows,
        "artifacts": {
            "benchmark_summary_json": str((out_root / "benchmark_summary.json").as_posix()),
            "benchmark_table_csv": str((out_root / "benchmark_table.csv").as_posix()),
        },
    }
    _write_json(out_root / "benchmark_summary.json", summary_payload)
    _write_csv(out_root / "benchmark_table.csv", all_rows)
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
    )
    print(json.dumps(payload.get("comparison", {}), ensure_ascii=False))


if __name__ == "__main__":
    main()
