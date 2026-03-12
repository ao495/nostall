from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence

from .destruction_engine import (
    SandboxStateV01,
    apply_destruction_v01,
    detect_convergence_v01,
    detect_stagnation_v01,
)
from .migration_engine import migrate_policies_v01, policy_diversity_v01


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clip01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _shannon_entropy(values: Sequence[float]) -> float:
    cleaned = [max(0.0, float(v)) for v in values]
    s = sum(cleaned)
    if s <= 0.0:
        return 0.0
    probs = [v / s for v in cleaned]
    out = 0.0
    for p in probs:
        if p > 0.0:
            out -= p * math.log(p)
    return float(out)


def _append_jsonl(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _sandbox_role_v01(sandbox_id: str) -> str:
    sid = str(sandbox_id).strip().lower()
    if sid == "normal":
        return "performance"
    if sid == "threshold_break":
        return "novelty"
    if sid == "memory_reset":
        return "diversity"
    if sid == "random_policy":
        return "law_discovery"
    if sid == "weight_mutation":
        return "mutation_heavy"
    return "performance"


@dataclass
class SandboxProfileV01:
    sandbox_id: str
    name: str
    destruction_kind: str
    score_weights: Dict[str, float]
    mutation_rate: float = 0.12
    branch_count: int = 8


@dataclass
class SandboxBreakerConfigV01:
    cycles: int = 50
    seed: int = 7
    stagnation_window: int = 5
    stagnation_min_improvement: float = 0.015
    convergence_window: int = 4
    convergence_min_diversity: float = 0.045
    time_trigger_interval: int = 10
    migration_interval: int = 5
    migration_rate: float = 0.25
    migration_elite_count: int = 1
    max_destructions_per_cycle: int = 2
    output_dir: str = "no_stall/research/sandbox_breaker/output_v01"
    profiles: List[SandboxProfileV01] = field(default_factory=list)


DEFAULT_PROFILES_V01: List[SandboxProfileV01] = [
    SandboxProfileV01(
        sandbox_id="normal",
        name="Normal",
        destruction_kind="normal",
        score_weights={"performance": 0.60, "novelty": 0.10, "diversity": 0.15, "law_discovery": 0.15},
    ),
    SandboxProfileV01(
        sandbox_id="threshold_break",
        name="Threshold Break",
        destruction_kind="threshold_break",
        score_weights={"performance": 0.45, "novelty": 0.15, "diversity": 0.25, "law_discovery": 0.15},
    ),
    SandboxProfileV01(
        sandbox_id="memory_reset",
        name="Memory Reset",
        destruction_kind="memory_reset",
        score_weights={"performance": 0.50, "novelty": 0.05, "diversity": 0.20, "law_discovery": 0.25},
    ),
    SandboxProfileV01(
        sandbox_id="weight_mutation",
        name="Weight Mutation",
        destruction_kind="weight_mutation",
        score_weights={"performance": 0.40, "novelty": 0.25, "diversity": 0.20, "law_discovery": 0.15},
    ),
    SandboxProfileV01(
        sandbox_id="random_policy",
        name="Random Policy",
        destruction_kind="random_policy",
        score_weights={"performance": 0.30, "novelty": 0.30, "diversity": 0.20, "law_discovery": 0.20},
    ),
]


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    total = sum(max(0.0, float(v)) for v in weights.values())
    if total <= 0.0:
        n = max(1, len(weights))
        return {k: 1.0 / float(n) for k in weights.keys()}
    return {k: max(0.0, float(v)) / total for k, v in weights.items()}


def _create_states(profiles: Sequence[SandboxProfileV01], rng: random.Random) -> List[SandboxStateV01]:
    states: List[SandboxStateV01] = []
    for profile in profiles:
        base_policy = {
            "performance": rng.uniform(0.3, 0.7),
            "novelty": rng.uniform(0.3, 0.7),
            "diversity": rng.uniform(0.3, 0.7),
            "law_discovery": rng.uniform(0.3, 0.7),
        }
        states.append(
            SandboxStateV01(
                sandbox_id=profile.sandbox_id,
                name=profile.name,
                policy=base_policy,
                score_weights=_normalize_weights(dict(profile.score_weights)),
                mutation_rate=float(profile.mutation_rate),
                branch_count=int(profile.branch_count),
            )
        )
    return states


def _evaluate_candidate(
    *,
    candidate: Dict[str, float],
    objective_center: Dict[str, float],
    memory_anchor: float,
) -> Dict[str, float]:
    performance = 1.0 - abs(candidate["performance"] - objective_center["performance"])
    novelty = abs(candidate["novelty"] - memory_anchor)
    diversity = abs(candidate["diversity"] - objective_center["diversity"])
    law_discovery = candidate["law_discovery"] * (0.6 + (0.4 * candidate["novelty"]))
    return {
        "performance": _clip01(performance),
        "novelty": _clip01(novelty),
        "diversity": _clip01(diversity),
        "law_discovery": _clip01(law_discovery),
    }


def _specialize_features_v01(
    *,
    sandbox_id: str,
    features: Dict[str, float],
) -> Dict[str, float]:
    role = _sandbox_role_v01(sandbox_id)
    out = {k: _clip01(v) for k, v in features.items()}
    if role == "performance":
        out["performance"] = _clip01(out["performance"] * 1.15)
        out["novelty"] = _clip01(out["novelty"] * 0.85)
    elif role == "novelty":
        out["novelty"] = _clip01((out["novelty"] * 1.20) + 0.05)
        out["performance"] = _clip01(out["performance"] * 0.90)
    elif role == "diversity":
        out["diversity"] = _clip01((out["diversity"] * 1.20) + 0.05)
        out["performance"] = _clip01(out["performance"] * 0.92)
    elif role == "law_discovery":
        out["law_discovery"] = _clip01((out["law_discovery"] * 1.25) + 0.05)
    elif role == "mutation_heavy":
        out["novelty"] = _clip01((out["novelty"] * 1.10) + 0.08)
        out["diversity"] = _clip01((out["diversity"] * 1.05) + 0.03)
        out["performance"] = _clip01(out["performance"] * 0.78)
    return out


def _run_one_cycle_for_state(
    *,
    state: SandboxStateV01,
    objective_center: Dict[str, float],
    rng: random.Random,
) -> Dict[str, Any]:
    branch_count = max(2, int(state.branch_count))
    mutation_rate = max(0.01, min(0.50, float(state.mutation_rate)))
    memory_anchor = (sum(state.memory_best_scores) / len(state.memory_best_scores)) if state.memory_best_scores else 0.50

    candidates: List[Dict[str, float]] = []
    feature_rows: List[Dict[str, float]] = []
    for _ in range(branch_count):
        candidate = {
            key: _clip01(base + rng.uniform(-mutation_rate, mutation_rate))
            for key, base in state.policy.items()
        }
        features = _specialize_features_v01(
            sandbox_id=state.sandbox_id,
            features=_evaluate_candidate(
            candidate=candidate,
            objective_center=objective_center,
            memory_anchor=memory_anchor,
            ),
        )
        score = 0.0
        for key, w in state.score_weights.items():
            score += float(w) * float(features.get(key, 0.0))
        candidates.append(candidate)
        feature_rows.append({**features, "score": _clip01(score)})

    best_idx = max(range(len(feature_rows)), key=lambda idx: feature_rows[idx]["score"])
    best_candidate = candidates[best_idx]
    best_features = feature_rows[best_idx]
    state.policy = dict(best_candidate)
    state.score_history.append(float(best_features["score"]))
    state.diversity_history.append(float(statistics.pstdev([r["score"] for r in feature_rows])))
    state.memory_best_scores.append(float(best_features["score"]))
    state.memory_best_scores = state.memory_best_scores[-20:]
    if best_features["law_discovery"] >= 0.72:
        state.law_count += 1
    return {
        "score": float(best_features["score"]),
        "features": best_features,
        "branch_count": branch_count,
        "mutation_rate": mutation_rate,
    }


def run_parallel_sandbox_breaker_v01(config: SandboxBreakerConfigV01 | None = None) -> Dict[str, Any]:
    cfg = config or SandboxBreakerConfigV01()
    profiles = cfg.profiles or list(DEFAULT_PROFILES_V01)
    rng = random.Random(int(cfg.seed))
    states = _create_states(profiles, rng)

    out_dir = Path(cfg.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    history_path = out_dir / "history.jsonl"
    events_path = out_dir / "events.jsonl"
    summary_path = out_dir / "summary.json"
    for p in (history_path, events_path):
        if p.exists():
            p.unlink()

    objective_center = {"performance": 0.78, "novelty": 0.45, "diversity": 0.62, "law_discovery": 0.56}
    total_migrations = 0
    total_destructions = 0
    total_cycles = max(1, int(cfg.cycles))

    for cycle in range(1, total_cycles + 1):
        objective_center["novelty"] = _clip01(objective_center["novelty"] + rng.uniform(-0.03, 0.03))
        objective_center["diversity"] = _clip01(objective_center["diversity"] + rng.uniform(-0.03, 0.03))

        cycle_rows: List[Dict[str, Any]] = []
        for state in states:
            metrics = _run_one_cycle_for_state(state=state, objective_center=objective_center, rng=rng)
            cycle_rows.append(
                {
                    "cycle": cycle,
                    "sandbox_id": state.sandbox_id,
                    "sandbox_role": _sandbox_role_v01(state.sandbox_id),
                    "sandbox_name": state.name,
                    "score": metrics["score"],
                    "diversity_score_std": state.diversity_history[-1],
                    "law_count": state.law_count,
                    "branch_count": metrics["branch_count"],
                    "mutation_rate": metrics["mutation_rate"],
                    "event": state.last_event,
                }
            )

        destruction_budget = max(0, int(cfg.max_destructions_per_cycle))
        for state in states:
            if destruction_budget <= 0:
                break
            stagnation = detect_stagnation_v01(
                state.score_history,
                window=int(cfg.stagnation_window),
                min_improvement=float(cfg.stagnation_min_improvement),
            )
            convergence = detect_convergence_v01(
                state.diversity_history,
                window=int(cfg.convergence_window),
                min_diversity=float(cfg.convergence_min_diversity),
            )
            time_trigger = (int(cfg.time_trigger_interval) > 0) and (cycle % int(cfg.time_trigger_interval) == 0)
            if not (stagnation or convergence or time_trigger):
                continue
            event_name = apply_destruction_v01(state, _find_kind(profiles, state.sandbox_id), rng)
            _append_jsonl(
                events_path,
                {
                    "ts": _now_iso(),
                    "cycle": cycle,
                    "type": "destruction",
                    "sandbox_id": state.sandbox_id,
                    "event": event_name,
                    "trigger": {
                        "stagnation": stagnation,
                        "convergence": convergence,
                        "time_trigger": time_trigger,
                    },
                },
            )
            total_destructions += 1
            destruction_budget -= 1

        if int(cfg.migration_interval) > 0 and cycle % int(cfg.migration_interval) == 0:
            migrations = migrate_policies_v01(
                states=states,
                migration_rate=float(cfg.migration_rate),
                elite_count=int(cfg.migration_elite_count),
                rng=rng,
            )
            for donor_id, target_id in migrations:
                _append_jsonl(
                    events_path,
                    {
                        "ts": _now_iso(),
                        "cycle": cycle,
                        "type": "migration",
                        "donor_sandbox_id": donor_id,
                        "target_sandbox_id": target_id,
                    },
                )
                total_migrations += 1

        global_diversity = policy_diversity_v01(states)
        exploration_entropy = _shannon_entropy(
            [state.score_history[-1] if state.score_history else 0.0 for state in states]
        )
        for row in cycle_rows:
            row["global_policy_diversity"] = global_diversity
            state = next((s for s in states if s.sandbox_id == row["sandbox_id"]), None)
            policy_entropy = _shannon_entropy(list(state.policy.values())) if state is not None else 0.0
            row["policy_entropy"] = policy_entropy
            row["exploration_entropy"] = exploration_entropy
            row["migration_count"] = int(state.migration_count) if state is not None else 0
            _append_jsonl(history_path, row)

    per_sandbox = []
    for state in states:
        best_score = max(state.score_history) if state.score_history else 0.0
        final_score = state.score_history[-1] if state.score_history else 0.0
        per_sandbox.append(
            {
                "sandbox_id": state.sandbox_id,
                "sandbox_name": state.name,
                "best_score": round(float(best_score), 6),
                "final_score": round(float(final_score), 6),
                "law_count": int(state.law_count),
                "destruction_count": int(state.destruction_count),
                "migration_count": int(state.migration_count),
                "last_event": state.last_event,
                "policy": {k: round(float(v), 6) for k, v in state.policy.items()},
            }
        )

    per_sandbox.sort(key=lambda row: row["best_score"], reverse=True)
    dominance_counts: Dict[str, int] = {}
    for state in states:
        dominance_counts[state.sandbox_id] = 0
    by_cycle: Dict[int, List[Dict[str, Any]]] = {}
    for line in history_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        by_cycle.setdefault(int(row.get("cycle", 0)), []).append(row)
    for rows in by_cycle.values():
        if not rows:
            continue
        winner = max(rows, key=lambda r: _clip01(r.get("score", 0.0)))
        sid = str(winner.get("sandbox_id", "")).strip()
        if sid:
            dominance_counts[sid] = int(dominance_counts.get(sid, 0)) + 1
    sandbox_dominance = ""
    if dominance_counts:
        sandbox_dominance = max(dominance_counts.keys(), key=lambda sid: dominance_counts[sid])
    summary = {
        "version": "v0.1",
        "generated_at": _now_iso(),
        "config": {
            **asdict(cfg),
            "profiles": [asdict(p) for p in profiles],
        },
        "result": {
            "cycles": total_cycles,
            "sandbox_count": len(states),
            "total_migrations": total_migrations,
            "total_destructions": total_destructions,
            "destruction_rate": round(total_destructions / float(max(1, total_cycles)), 6),
            "sandbox_dominance": sandbox_dominance,
            "dominance_counts": dominance_counts,
            "winner_sandbox_id": per_sandbox[0]["sandbox_id"] if per_sandbox else "",
            "sandboxes": per_sandbox,
        },
        "artifacts": {
            "history_jsonl": str(history_path.as_posix()),
            "events_jsonl": str(events_path.as_posix()),
            "summary_json": str(summary_path.as_posix()),
        },
    }
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def _find_kind(profiles: Sequence[SandboxProfileV01], sandbox_id: str) -> str:
    for profile in profiles:
        if profile.sandbox_id == sandbox_id:
            return profile.destruction_kind
    return "normal"


def _load_config_from_json(path: str | Path) -> SandboxBreakerConfigV01:
    p = Path(path)
    raw = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("設定ファイルは JSON object である必要があります。")
    profiles_raw = raw.get("profiles", [])
    profiles: List[SandboxProfileV01] = []
    if isinstance(profiles_raw, list):
        for row in profiles_raw:
            if not isinstance(row, dict):
                continue
            profiles.append(
                SandboxProfileV01(
                    sandbox_id=str(row.get("sandbox_id", "sandbox")),
                    name=str(row.get("name", "Sandbox")),
                    destruction_kind=str(row.get("destruction_kind", "normal")),
                    score_weights=dict(row.get("score_weights", {})),
                    mutation_rate=float(row.get("mutation_rate", 0.12)),
                    branch_count=int(row.get("branch_count", 8)),
                )
            )
    cfg = SandboxBreakerConfigV01(
        cycles=int(raw.get("cycles", 50)),
        seed=int(raw.get("seed", 7)),
        stagnation_window=int(raw.get("stagnation_window", 5)),
        stagnation_min_improvement=float(raw.get("stagnation_min_improvement", 0.015)),
        convergence_window=int(raw.get("convergence_window", 4)),
        convergence_min_diversity=float(raw.get("convergence_min_diversity", 0.045)),
        time_trigger_interval=int(raw.get("time_trigger_interval", 10)),
        migration_interval=int(raw.get("migration_interval", 5)),
        migration_rate=float(raw.get("migration_rate", 0.25)),
        migration_elite_count=int(raw.get("migration_elite_count", 1)),
        max_destructions_per_cycle=int(raw.get("max_destructions_per_cycle", 2)),
        output_dir=str(raw.get("output_dir", "no_stall/research/sandbox_breaker/output_v01")),
        profiles=profiles,
    )
    return cfg


def main() -> None:
    parser = argparse.ArgumentParser(description="並列サンドボックス破壊プロトタイプ v01")
    parser.add_argument("--config", type=str, default="", help="JSON 設定ファイルパス")
    parser.add_argument("--cycles", type=int, default=50, help="実行サイクル数")
    parser.add_argument("--seed", type=int, default=7, help="乱数シード")
    parser.add_argument(
        "--output-dir",
        type=str,
        default="no_stall/research/sandbox_breaker/output_v01",
        help="出力ディレクトリ",
    )
    args = parser.parse_args()

    if args.config:
        config = _load_config_from_json(args.config)
    else:
        config = SandboxBreakerConfigV01(cycles=int(args.cycles), seed=int(args.seed), output_dir=str(args.output_dir))
    summary = run_parallel_sandbox_breaker_v01(config)
    print(json.dumps(summary["result"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
