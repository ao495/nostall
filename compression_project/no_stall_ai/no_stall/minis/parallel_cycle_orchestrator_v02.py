from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from .solver_mini_v01 import solve_problem_v01

_DEFAULT_VIEWS = [
    "abstract",
    "implementation",
    "counterexample",
    "drift_probe",
    "constraint_hard",
    "multiview_logic",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(v)))


def _default_problem(view: str, cfg: Dict[str, Any] | None = None) -> Dict[str, Any]:
    cfg = cfg or {}
    return {
        "view": view,
        "problem_id": cfg.get("problem_id", f"{view}_0001"),
        "problem_text": cfg.get("problem_text", f"{view} 視点で弱点を探索せよ"),
        "metadata": {
            "difficulty": _clamp(cfg.get("difficulty", 0.65)),
            "expected_structure": list(cfg.get("expected_structure", ["tree", "constraint"])),
            "seed": int(cfg.get("seed", 0)),
        },
    }


def _build_problem(view: str, cfg: Any) -> Dict[str, Any] | None:
    if callable(cfg):
        problem = cfg(view)
        return problem if isinstance(problem, dict) else None
    if isinstance(cfg, dict):
        return _default_problem(view, cfg)
    return _default_problem(view)


def _solve_problem(view: str, problem: Dict[str, Any], cfg: Any) -> Dict[str, Any]:
    if callable(cfg):
        result = cfg(problem)
        if isinstance(result, dict):
            return result
    base_confidence = 0.62
    if isinstance(cfg, dict):
        try:
            base_confidence = float(cfg.get("base_confidence", 0.62))
        except (TypeError, ValueError):
            base_confidence = 0.62

    solved = solve_problem_v01(
        {
            "id": problem.get("problem_id"),
            "kind": "topic_resolution",
            "severity": "medium",
            "signals": {"topic": view},
        },
        context={"safe_mode": False},
        base_confidence=base_confidence,
    )
    confidence = _clamp(solved.get("confidence", base_confidence))
    return {
        "view": view,
        "problem_id": problem.get("problem_id"),
        "solution_text": solved.get("answer", ""),
        "solution_structure": {
            "layers": 2,
            "consistency_score": _clamp(confidence + 0.2),
            "contradiction": False,
        },
        "local_metrics": {
            "drift": _clamp(0.35 - confidence * 0.2),
            "stability": _clamp(confidence),
            "novelty": 0.4,
        },
    }


def _compute_local_c_index(solution: Dict[str, Any]) -> float:
    structure = solution.get("solution_structure", {})
    metrics = solution.get("local_metrics", {})
    stability = _clamp(metrics.get("stability", 0.0))
    drift = _clamp(metrics.get("drift", 1.0))
    novelty = _clamp(metrics.get("novelty", 0.0))
    consistency = _clamp(structure.get("consistency_score", 0.0))
    score = 0.4 * stability + 0.3 * (1.0 - drift) + 0.2 * consistency + 0.1 * novelty
    return _clamp(score)


def _local_fuse(view: str, solution: Dict[str, Any], fuse_config: Dict[str, Any]) -> Dict[str, Any]:
    structure = solution.get("solution_structure", {}) if isinstance(solution, dict) else {}
    metrics = solution.get("local_metrics", {}) if isinstance(solution, dict) else {}
    consistency = _clamp(structure.get("consistency_score", 0.0))
    contradiction = bool(structure.get("contradiction", False))
    drift = _clamp(metrics.get("drift", 1.0))
    drift_limit = float(fuse_config.get("local_drift_limit", 0.7))
    consistency_min = float(fuse_config.get("local_consistency_min", 0.5))

    if consistency < consistency_min:
        return {
            "ok": False,
            "view": view,
            "reason": "low_consistency",
            "flags": {"drift_spike": drift > drift_limit, "contradiction": contradiction},
        }
    if contradiction:
        return {
            "ok": False,
            "view": view,
            "reason": "contradiction",
            "flags": {"drift_spike": drift > drift_limit, "contradiction": True},
        }
    if drift > drift_limit:
        return {
            "ok": False,
            "view": view,
            "reason": "drift_spike",
            "flags": {"drift_spike": True, "contradiction": False},
        }

    fused_text = str(solution.get("solution_text", "")).strip()
    local_c_index = _compute_local_c_index(solution)
    return {
        "ok": True,
        "view": view,
        "fused_text": fused_text,
        "fused_quality": _clamp((consistency + _clamp(metrics.get("stability", 0.0))) / 2.0),
        "local_c_index": local_c_index,
        "drift": drift,
        "cross_contradiction": bool(solution.get("cross_contradiction", False)),
        "flags": {"drift_spike": False, "contradiction": False},
    }


def _global_fallback(reason: str, local_ok: List[Dict[str, Any]], dropped_views: List[str]) -> Dict[str, Any]:
    return {
        "global_summary": "Fallback: insufficient stable views",
        "global_c_index": 0.0,
        "fuse_details": {
            "views_used": [x.get("view") for x in local_ok],
            "dropped_views": dropped_views,
            "reason": reason,
        },
        "flags": {"global_instability": True, "fallback_used": True},
    }


def _global_fuse(local_results: Dict[str, Dict[str, Any]], fuse_config: Dict[str, Any]) -> Dict[str, Any]:
    min_views = int(fuse_config.get("min_views", 3))
    drift_limit = float(fuse_config.get("global_mean_drift_limit", 0.6))
    max_cross_contra = int(fuse_config.get("max_cross_contradictions", 1))

    local_ok = [v for v in local_results.values() if v.get("ok")]
    dropped_views = [k for k, v in local_results.items() if not v.get("ok")]
    if len(local_ok) < min_views:
        return _global_fallback("insufficient_views", local_ok, dropped_views)

    cross_contradictions = sum(1 for x in local_ok if x.get("cross_contradiction", False))
    if cross_contradictions >= max_cross_contra + 1:
        return _global_fallback("cross_contradiction", local_ok, dropped_views)

    mean_drift = sum(float(x.get("drift", 0.0)) for x in local_ok) / float(len(local_ok))
    if mean_drift > drift_limit:
        return _global_fallback("mean_drift_high", local_ok, dropped_views)

    views_used = [x.get("view") for x in local_ok]
    base = sum(float(x.get("local_c_index", 0.0)) for x in local_ok) / float(len(local_ok))
    diversity_penalty = float(len(dropped_views)) * 0.05
    drift_penalty = max(mean_drift - 0.3, 0.0) * 0.5
    global_c_index = max(0.0, base - diversity_penalty - drift_penalty)
    summary_lines = [f"[{x.get('view')}] {x.get('fused_text', '')}" for x in local_ok]
    return {
        "global_summary": "\n".join(summary_lines),
        "global_c_index": _clamp(global_c_index),
        "fuse_details": {"views_used": views_used, "dropped_views": dropped_views},
        "flags": {"global_instability": False, "fallback_used": False},
    }


def run_parallel_cycle_v02(
    views: List[str],
    problem_generator_configs: Dict[str, Any],
    solver_configs: Dict[str, Any],
    fuse_config: Dict[str, Any],
    output_report_path: str,
    return_dict: bool = False,
):
    active_views = views if views else list(_DEFAULT_VIEWS)
    local_results: Dict[str, Dict[str, Any]] = {}
    problems: Dict[str, Dict[str, Any]] = {}
    solutions: Dict[str, Dict[str, Any]] = {}

    for view in active_views:
        p_cfg = problem_generator_configs.get(view) if isinstance(problem_generator_configs, dict) else None
        problem = _build_problem(view, p_cfg)
        if not isinstance(problem, dict):
            local_results[view] = {"ok": False, "view": view, "reason": "problem_generation_failed"}
            continue
        problems[view] = problem

        s_cfg = solver_configs.get(view) if isinstance(solver_configs, dict) else None
        solution = _solve_problem(view, problem, s_cfg)
        solutions[view] = solution
        local_results[view] = _local_fuse(view, solution, fuse_config if isinstance(fuse_config, dict) else {})

    global_result = _global_fuse(local_results, fuse_config if isinstance(fuse_config, dict) else {})
    report = {
        "version": "v0.2",
        "timestamp": _now_iso(),
        "views": active_views,
        "problems": problems,
        "solutions": solutions,
        "local": local_results,
        "global": global_result,
    }

    out_path = Path(output_report_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if return_dict:
        return report
    return None


def _load_json_file(path: str) -> Dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload if isinstance(payload, dict) else {}


def _parse_views(raw: str) -> List[str]:
    items = [x.strip() for x in str(raw).split(",")]
    return [x for x in items if x]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run NoStall parallel reinforcement cycle v0.2")
    parser.add_argument("--views", type=str, default=",".join(_DEFAULT_VIEWS))
    parser.add_argument("--problem-generator-config", type=str, required=True)
    parser.add_argument("--solver-config", type=str, required=True)
    parser.add_argument("--fuse-config", type=str, required=True)
    parser.add_argument("--output-report-path", type=str, required=True)
    parser.add_argument("--print-summary", action="store_true")
    args = parser.parse_args()

    views = _parse_views(args.views)
    problem_cfg = _load_json_file(args.problem_generator_config)
    solver_cfg = _load_json_file(args.solver_config)
    fuse_cfg = _load_json_file(args.fuse_config)
    report = run_parallel_cycle_v02(
        views=views,
        problem_generator_configs=problem_cfg,
        solver_configs=solver_cfg,
        fuse_config=fuse_cfg,
        output_report_path=args.output_report_path,
        return_dict=True,
    )
    if args.print_summary:
        global_payload = report.get("global", {}) if isinstance(report, dict) else {}
        print(
            json.dumps(
                {
                    "version": report.get("version"),
                    "views": len(report.get("views", [])),
                    "global_c_index": global_payload.get("global_c_index", 0.0),
                    "fallback": (global_payload.get("flags", {}) or {}).get("fallback_used", False),
                },
                ensure_ascii=False,
            )
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
