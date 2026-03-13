from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

from .destruction_engine import (
    SandboxStateV01,
    apply_destruction_v01,
    detect_convergence_v01,
    detect_stagnation_v01,
)
from .migration_engine import migrate_policies_v01
from .run_parallel_sandbox_v01 import DEFAULT_PROFILES_V01, SandboxProfileV01


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _clip01(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _normalize_weights(weights: Dict[str, float]) -> Dict[str, float]:
    s = sum(max(0.0, float(v)) for v in weights.values())
    if s <= 0.0:
        n = max(1, len(weights))
        return {k: 1.0 / float(n) for k in weights.keys()}
    return {k: max(0.0, float(v)) / s for k, v in weights.items()}


def _entropy(values: Sequence[float]) -> float:
    vals = [max(0.0, float(v)) for v in values]
    s = sum(vals)
    if s <= 0.0:
        return 0.0
    out = 0.0
    for v in vals:
        p = v / s
        if p > 0.0:
            out -= p * math.log(p)
    return out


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


def _specialize_features_v01(
    *,
    sandbox_id: str,
    performance: float,
    novelty: float,
    diversity: float,
    law_discovery: float,
    mutation_tag: str,
) -> Dict[str, float]:
    role = _sandbox_role_v01(sandbox_id)
    features = {
        "performance": _clip01(performance),
        "novelty": _clip01(novelty),
        "diversity": _clip01(diversity),
        "law_discovery": _clip01(law_discovery),
    }
    if role == "performance":
        features["performance"] = _clip01(features["performance"] * 1.15)
        features["novelty"] = _clip01(features["novelty"] * 0.85)
    elif role == "novelty":
        features["novelty"] = _clip01((features["novelty"] * 1.20) + 0.05)
        features["performance"] = _clip01(features["performance"] * 0.90)
    elif role == "diversity":
        features["diversity"] = _clip01((features["diversity"] * 1.20) + 0.05)
        features["performance"] = _clip01(features["performance"] * 0.92)
    elif role == "law_discovery":
        features["law_discovery"] = _clip01((features["law_discovery"] * 1.25) + 0.05)
        features["novelty"] = _clip01(features["novelty"] * 0.95)
    elif role == "mutation_heavy":
        mutation_bonus = 0.12 if mutation_tag in {"merge", "migration"} else 0.05
        features["novelty"] = _clip01((features["novelty"] * 1.10) + mutation_bonus)
        features["diversity"] = _clip01((features["diversity"] * 1.05) + 0.03)
        # Keep this sandbox exploratory instead of globally dominant.
        features["performance"] = _clip01(features["performance"] * 0.78)
    return features


@dataclass
class SandboxEvaluatorConfigV01:
    seed: int = 7
    score_blend_alpha: float = 0.25
    stagnation_window: int = 3
    stagnation_min_improvement: float = 0.01
    convergence_window: int = 3
    convergence_min_diversity: float = 0.02
    time_trigger_interval: int = 5
    migration_interval: int = 3
    migration_rate: float = 0.20
    migration_elite_count: int = 1
    max_destructions_per_cycle: int = 2
    post_switch_settling_cycles: int = 0
    post_switch_destruction_scale: float = 0.30
    post_switch_migration_scale: float = 0.50
    post_switch_refinement_cycles: int = 0
    post_switch_refinement_mutation_scale: float = 0.50
    post_switch_refinement_branch_bonus: int = 1
    post_switch_threshold_break_bias_cycles: int = 0
    post_switch_threshold_break_score_bonus: float = 0.0
    profiles: List[SandboxProfileV01] | None = None


def _load_profiles_from_json(config_path: str | Path) -> List[SandboxProfileV01]:
    p = Path(config_path)
    if not p.exists():
        return list(DEFAULT_PROFILES_V01)
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return list(DEFAULT_PROFILES_V01)
    if not isinstance(raw, dict):
        return list(DEFAULT_PROFILES_V01)
    rows = raw.get("profiles", [])
    if not isinstance(rows, list) or not rows:
        return list(DEFAULT_PROFILES_V01)
    out: List[SandboxProfileV01] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        out.append(
            SandboxProfileV01(
                sandbox_id=str(row.get("sandbox_id", "sandbox")),
                name=str(row.get("name", "Sandbox")),
                destruction_kind=str(row.get("destruction_kind", "normal")),
                score_weights=dict(row.get("score_weights", {})),
                mutation_rate=float(row.get("mutation_rate", 0.12)),
                branch_count=int(row.get("branch_count", 8)),
            )
        )
    return out if out else list(DEFAULT_PROFILES_V01)


class SandboxPopulationEvaluatorV01:
    def __init__(self, config: SandboxEvaluatorConfigV01) -> None:
        self.config = config
        self.rng = random.Random(int(config.seed))
        profiles = config.profiles or list(DEFAULT_PROFILES_V01)
        self._profiles = profiles
        self._profile_map = {p.sandbox_id: p for p in profiles}
        self._base_profile_map = {p.sandbox_id: p for p in profiles}
        self._states: Dict[str, SandboxStateV01] = {}
        for p in profiles:
            self._states[p.sandbox_id] = SandboxStateV01(
                sandbox_id=p.sandbox_id,
                name=p.name,
                policy={
                    "performance": self.rng.uniform(0.3, 0.7),
                    "novelty": self.rng.uniform(0.3, 0.7),
                    "diversity": self.rng.uniform(0.3, 0.7),
                    "law_discovery": self.rng.uniform(0.3, 0.7),
                },
                score_weights=_normalize_weights(dict(p.score_weights)),
                mutation_rate=float(p.mutation_rate),
                branch_count=int(p.branch_count),
            )
        self._previous_dominance = ""
        self._settling_cycles_remaining = 0
        self._refinement_target = ""
        self._refinement_cycles_remaining = 0
        self._threshold_break_bias_cycles_remaining = 0

    def _sandbox_for_row(self, row: Dict[str, Any], idx: int) -> str:
        civ_id = str(row.get("civilization_id", "")).strip() or f"idx_{idx}"
        sids = [p.sandbox_id for p in self._profiles]
        if not sids:
            return "normal"
        digest = hashlib.sha1(civ_id.encode("utf-8")).digest()
        key = int.from_bytes(digest[:8], byteorder="big", signed=False)
        return sids[key % len(sids)]

    def evaluate_population(
        self,
        population: List[Dict[str, Any]],
        context: Dict[str, Any] | None = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        ctx = context or {}
        cycle = int(ctx.get("generation", 0))
        alpha = _clip01(self.config.score_blend_alpha)
        if not population:
            return population, {
                "generation": cycle,
                "enabled": True,
                "exploration_entropy": 0.0,
                "policy_entropy": 0.0,
                "migration_count": 0,
                "sandbox_dominance": "",
                "sandbox_rows": [],
            }

        refinement_active = bool(self._refinement_target) and self._refinement_cycles_remaining > 0
        for sid in list(self._states.keys()):
            self._reset_state_to_profile_defaults(sid)
        if refinement_active:
            self._apply_refinement_bonus(self._refinement_target)

        max_law = max(_safe_float(row.get("law_candidate_count", 0.0), 0.0) for row in population)
        if max_law <= 0.0:
            max_law = 1.0
        sandbox_rows: Dict[str, List[Dict[str, Any]]] = {}
        out_rows: List[Dict[str, Any]] = []

        for idx, row in enumerate(population):
            sid = self._sandbox_for_row(row, idx)
            state = self._states.get(sid)
            if state is None:
                continue
            base_score = _safe_float(row.get("selection_score", 0.0), 0.0)
            performance = _clip01(_safe_float(row.get("avg_winner_score", base_score), base_score))
            novelty = 0.85 if str(row.get("mutation_tag", "")).strip() in {"merge", "migration"} else 0.35
            novelty = _clip01(novelty + self.rng.uniform(-0.07, 0.07))
            diversity = _clip01(_safe_float(row.get("validated_rate", 0.0), 0.0) * 0.7 + novelty * 0.3)
            law_discovery = _clip01(_safe_float(row.get("law_candidate_count", 0), 0.0) / max_law)
            mutation_tag = str(row.get("mutation_tag", "")).strip()
            features = _specialize_features_v01(
                sandbox_id=sid,
                performance=performance,
                novelty=novelty,
                diversity=diversity,
                law_discovery=law_discovery,
                mutation_tag=mutation_tag,
            )
            sb_score = (
                state.score_weights.get("performance", 0.0) * features["performance"]
                + state.score_weights.get("novelty", 0.0) * features["novelty"]
                + state.score_weights.get("diversity", 0.0) * features["diversity"]
                + state.score_weights.get("law_discovery", 0.0) * features["law_discovery"]
            )
            if sid == "threshold_break" and self._threshold_break_bias_cycles_remaining > 0:
                sb_score = _clip01(sb_score + max(0.0, float(self.config.post_switch_threshold_break_score_bonus)))
            blended = ((1.0 - alpha) * base_score) + (alpha * sb_score)
            mod_row = dict(row)
            mod_row["selection_score_pre_sandbox"] = round(base_score, 6)
            mod_row["selection_score"] = round(blended, 6)
            mod_row["sandbox_id"] = sid
            mod_row["sandbox_role"] = _sandbox_role_v01(sid)
            mod_row["sandbox_score"] = round(sb_score, 6)
            mod_row["sandbox_features"] = {
                "performance": round(features["performance"], 6),
                "novelty": round(features["novelty"], 6),
                "diversity": round(features["diversity"], 6),
                "law_discovery": round(features["law_discovery"], 6),
            }
            out_rows.append(mod_row)
            sandbox_rows.setdefault(sid, []).append(mod_row)

        destruction_budget = max(0, int(self.config.max_destructions_per_cycle))
        destruction_count_cycle = 0
        current_dominance = ""
        if out_rows:
            best_now = max(out_rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0))
            current_dominance = str(best_now.get("sandbox_id", ""))
        dominance_changed = bool(
            current_dominance and self._previous_dominance and current_dominance != self._previous_dominance
        )
        if dominance_changed:
            self._settling_cycles_remaining = max(0, int(self.config.post_switch_settling_cycles))
            self._refinement_target = current_dominance
            self._refinement_cycles_remaining = max(0, int(self.config.post_switch_refinement_cycles))
            self._threshold_break_bias_cycles_remaining = max(
                0,
                int(self.config.post_switch_threshold_break_bias_cycles),
            )
        in_settling_window = self._settling_cycles_remaining > 0
        effective_destruction_budget = destruction_budget
        if in_settling_window:
            effective_destruction_budget = max(
                0,
                int(round(destruction_budget * max(0.0, float(self.config.post_switch_destruction_scale)))),
            )
        for sid, rows in sandbox_rows.items():
            state = self._states[sid]
            if rows:
                local_best = max(_safe_float(r.get("selection_score", 0.0), 0.0) for r in rows)
                local_scores = [_safe_float(r.get("selection_score", 0.0), 0.0) for r in rows]
                local_div = (max(local_scores) - min(local_scores)) if len(local_scores) > 1 else 0.0
                state.score_history.append(local_best)
                state.diversity_history.append(local_div)
                state.memory_best_scores.append(local_best)
                state.memory_best_scores = state.memory_best_scores[-20:]

            if effective_destruction_budget <= 0:
                continue
            stagnation = detect_stagnation_v01(
                state.score_history,
                window=max(2, int(self.config.stagnation_window)),
                min_improvement=float(self.config.stagnation_min_improvement),
            )
            convergence = detect_convergence_v01(
                state.diversity_history,
                window=max(2, int(self.config.convergence_window)),
                min_diversity=float(self.config.convergence_min_diversity),
            )
            time_trigger = int(self.config.time_trigger_interval) > 0 and cycle > 0 and (
                cycle % int(self.config.time_trigger_interval) == 0
            )
            if stagnation or convergence or time_trigger:
                profile = self._profile_map.get(sid)
                kind = profile.destruction_kind if profile is not None else "normal"
                apply_destruction_v01(state, kind, self.rng)
                destruction_count_cycle += 1
                effective_destruction_budget -= 1

        migrations = []
        effective_migration_rate = float(self.config.migration_rate)
        if in_settling_window:
            effective_migration_rate = max(
                0.0,
                effective_migration_rate * max(0.0, float(self.config.post_switch_migration_scale)),
            )
        if int(self.config.migration_interval) > 0 and cycle > 0 and cycle % int(self.config.migration_interval) == 0:
            migrations = migrate_policies_v01(
                states=list(self._states.values()),
                migration_rate=effective_migration_rate,
                elite_count=max(1, int(self.config.migration_elite_count)),
                rng=self.rng,
            )

        exploration_entropy = _entropy([_safe_float(r.get("selection_score", 0.0), 0.0) for r in out_rows])
        policy_entropy = 0.0
        if self._states:
            policy_entropy = sum(_entropy(list(s.policy.values())) for s in self._states.values()) / len(self._states)
        migration_count = int(sum(int(s.migration_count) for s in self._states.values()))
        dominance = ""
        if out_rows:
            best_row = max(out_rows, key=lambda r: _safe_float(r.get("selection_score", 0.0), 0.0))
            dominance = str(best_row.get("sandbox_id", ""))
        if current_dominance:
            self._previous_dominance = current_dominance
        if in_settling_window and self._settling_cycles_remaining > 0:
            self._settling_cycles_remaining -= 1
        if refinement_active and self._refinement_cycles_remaining > 0:
            self._refinement_cycles_remaining -= 1
        if self._refinement_cycles_remaining <= 0:
            self._refinement_target = ""
        if self._threshold_break_bias_cycles_remaining > 0:
            self._threshold_break_bias_cycles_remaining -= 1

        sandbox_metrics: List[Dict[str, Any]] = []
        for sid, state in self._states.items():
            sandbox_metrics.append(
                {
                    "sandbox_id": sid,
                    "sandbox_role": _sandbox_role_v01(sid),
                    "destruction_count": int(state.destruction_count),
                    "migration_count": int(state.migration_count),
                    "policy_entropy": round(_entropy(list(state.policy.values())), 6),
                    "best_score": round(max(state.score_history) if state.score_history else 0.0, 6),
                }
            )
        sandbox_metrics.sort(key=lambda r: r.get("sandbox_id", ""))

        metrics = {
            "generation": int(cycle),
            "enabled": True,
            "exploration_entropy": round(exploration_entropy, 6),
            "policy_entropy": round(policy_entropy, 6),
            "migration_count": migration_count,
            "sandbox_dominance": dominance,
            "destruction_count_cycle": int(destruction_count_cycle),
            "destruction_count_total": int(sum(s["destruction_count"] for s in sandbox_metrics)),
            "migration_events": int(len(migrations)),
            "dominance_change": bool(dominance_changed),
            "settling_window_active": bool(in_settling_window),
            "settling_cycles_remaining": int(self._settling_cycles_remaining),
            "effective_destruction_budget": int(effective_destruction_budget),
            "effective_migration_rate": round(effective_migration_rate, 6),
            "refinement_bonus_active": bool(refinement_active),
            "refinement_target": str(self._refinement_target),
            "refinement_cycles_remaining": int(self._refinement_cycles_remaining),
            "threshold_break_bias_active": bool(self._threshold_break_bias_cycles_remaining > 0),
            "threshold_break_bias_cycles_remaining": int(self._threshold_break_bias_cycles_remaining),
            "sandbox_rows": sandbox_metrics,
        }
        return out_rows, metrics

    def _reset_state_to_profile_defaults(self, sandbox_id: str) -> None:
        state = self._states.get(sandbox_id)
        profile = self._base_profile_map.get(sandbox_id)
        if state is None or profile is None:
            return
        state.mutation_rate = float(profile.mutation_rate)
        state.branch_count = int(profile.branch_count)

    def _apply_refinement_bonus(self, sandbox_id: str) -> None:
        state = self._states.get(sandbox_id)
        if state is None:
            return
        state.mutation_rate = max(
            0.01,
            float(state.mutation_rate) * max(0.0, float(self.config.post_switch_refinement_mutation_scale)),
        )
        state.branch_count = max(
            2,
            int(state.branch_count) + max(0, int(self.config.post_switch_refinement_branch_bonus)),
        )


def build_population_evaluator_v01(
    *,
    config_path: str = "",
    seed: int = 7,
    score_blend_alpha: float = 0.25,
    migration_rate: float = 0.20,
    max_destructions_per_cycle: int = 2,
    post_switch_settling_cycles: int = 0,
    post_switch_destruction_scale: float = 0.30,
    post_switch_migration_scale: float = 0.50,
    post_switch_refinement_cycles: int = 0,
    post_switch_refinement_mutation_scale: float = 0.50,
    post_switch_refinement_branch_bonus: int = 1,
    post_switch_threshold_break_bias_cycles: int = 0,
    post_switch_threshold_break_score_bonus: float = 0.0,
) -> SandboxPopulationEvaluatorV01:
    profiles = _load_profiles_from_json(config_path) if str(config_path).strip() else list(DEFAULT_PROFILES_V01)
    cfg = SandboxEvaluatorConfigV01(
        seed=int(seed),
        score_blend_alpha=float(score_blend_alpha),
        migration_rate=float(migration_rate),
        max_destructions_per_cycle=int(max_destructions_per_cycle),
        post_switch_settling_cycles=int(post_switch_settling_cycles),
        post_switch_destruction_scale=float(post_switch_destruction_scale),
        post_switch_migration_scale=float(post_switch_migration_scale),
        post_switch_refinement_cycles=int(post_switch_refinement_cycles),
        post_switch_refinement_mutation_scale=float(post_switch_refinement_mutation_scale),
        post_switch_refinement_branch_bonus=int(post_switch_refinement_branch_bonus),
        post_switch_threshold_break_bias_cycles=int(post_switch_threshold_break_bias_cycles),
        post_switch_threshold_break_score_bonus=float(post_switch_threshold_break_score_bonus),
        profiles=profiles,
    )
    return SandboxPopulationEvaluatorV01(cfg)
