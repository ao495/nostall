from __future__ import annotations

import random
from typing import Dict, List, Tuple

from .destruction_engine import SandboxStateV01


def migrate_policies_v01(
    *,
    states: List[SandboxStateV01],
    migration_rate: float,
    elite_count: int,
    rng: random.Random,
) -> List[Tuple[str, str]]:
    if not states:
        return []
    migration_rate = max(0.0, min(1.0, float(migration_rate)))
    elite_n = max(1, min(len(states), int(elite_count)))
    ranked = sorted(states, key=lambda s: (max(s.score_history) if s.score_history else 0.0), reverse=True)
    elites = ranked[:elite_n]
    elite_ids = {e.sandbox_id for e in elites}
    events: List[Tuple[str, str]] = []
    for target in states:
        if target.sandbox_id in elite_ids:
            continue
        donor = rng.choice(elites)
        for key in target.policy.keys():
            donor_v = donor.policy.get(key, 0.5)
            target_v = target.policy.get(key, 0.5)
            target.policy[key] = ((1.0 - migration_rate) * target_v) + (migration_rate * donor_v)
        donor.migration_count += 1
        target.migration_count += 1
        target.last_event = f"migration:{donor.sandbox_id}->{target.sandbox_id}"
        events.append((donor.sandbox_id, target.sandbox_id))
    return events


def policy_diversity_v01(states: List[SandboxStateV01]) -> float:
    if len(states) < 2:
        return 0.0
    keys = list(states[0].policy.keys())
    pairs = 0
    total = 0.0
    for i in range(len(states)):
        for j in range(i + 1, len(states)):
            pairs += 1
            dist = 0.0
            for key in keys:
                dist += abs(states[i].policy.get(key, 0.0) - states[j].policy.get(key, 0.0))
            total += dist / float(max(1, len(keys)))
    return total / float(max(1, pairs))
