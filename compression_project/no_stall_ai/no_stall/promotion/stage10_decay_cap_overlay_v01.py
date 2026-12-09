"""
stage10_decay_cap_overlay_v01.py
Phase 5.1 - Stage 10: History-aware Decay Cap Overlay (DOWNGRADE-ONLY).

Stage 6 assigns a lifecycle_status from a single snapshot. Stage 9 records each
Stage 7+8 run (incl. decay_factor) into an append-only history. Stage 10 reads
both and applies ONE policy:

    if the most recent N history events for the cluster ALL have
    decay_factor < threshold  (defaults: N=2, threshold=0.85)
    then cap the lifecycle at WATCHING.

    Stage 6 lifecycle_status  ─┐
                               ├─> Stage 10 cap ─> effective_lifecycle_status
    Stage 9 history (cluster) ─┘                   + cap_reason

Guarantees:
    - DOWNGRADE-ONLY: it can lower STABLE_SOFT / HARD_ELIGIBLE / HARD_APPROVED to
      WATCHING. It never raises a status (CANDIDATE / WATCHING / DEGRADED and
      unknown statuses pass through unchanged).
    - NON-DESTRUCTIVE: the Stage 6 lifecycle_status is kept as-is next to the new
      effective_lifecycle_status; nothing is rewritten (Stage 6 result, Stage 9
      JSONL).
    - FROZEN CORE UNTOUCHED: no Stage 1-7 module is edited or runtime-imported.
      Inputs are read structurally (duck-typed); only the Stage 9 store is
      imported, and only for the CLI / store convenience path.
    - Missing data never triggers a cap: a missing / non-numeric decay_factor in
      the window, or fewer than N events, means "cannot confirm a streak".

cluster_id is caller-supplied when needed (explicit argument > the lifecycle
result's own cluster_id). No automatic decision->cluster mapping here.

Run as a script (manual trial):
    python no_stall/promotion/stage10_decay_cap_overlay_v01.py \
        --lifecycle-status STABLE_SOFT --cluster-id cluster_00 \
        --history reports/promotion/lifecycle_history_v01.jsonl \
        [--threshold 0.85] [--consecutive 2]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from no_stall.promotion.stage9_lifecycle_persistence_v01 import (
    DEFAULT_STORE_PATH,
    LifecyclePersistenceStoreV01,
)

SCHEMA_VERSION = "decay_cap_overlay_v01"

DEFAULT_DECAY_THRESHOLD = 0.85
DEFAULT_CONSECUTIVE_REQUIRED = 2

CAP_STATUS = "WATCHING"

# Statuses strictly above WATCHING - the only ones the cap may lower.
# Mirrors Stage 6 LIFECYCLE_STATES without importing it (keeps Stage 10 decoupled).
CAPPABLE_STATUSES = frozenset({"STABLE_SOFT", "HARD_ELIGIBLE", "HARD_APPROVED"})


# ============================================================================
# 1. CONFIG
# ============================================================================


@dataclass(frozen=True)
class DecayCapConfigV01:
    """Tunable starting point. threshold=0.85 / consecutive=2 are defaults only."""

    decay_threshold: float = DEFAULT_DECAY_THRESHOLD
    consecutive_required: int = DEFAULT_CONSECUTIVE_REQUIRED

    def __post_init__(self) -> None:
        t = self.decay_threshold
        if isinstance(t, bool) or not isinstance(t, (int, float)) or math.isnan(t):
            raise ValueError(f"decay_threshold must be a number, got {t!r}")
        if not 0.0 <= float(t) <= 1.0:
            raise ValueError(f"decay_threshold must be in [0, 1], got {t!r}")
        n = self.consecutive_required
        if isinstance(n, bool) or not isinstance(n, int) or n < 1:
            raise ValueError(f"consecutive_required must be an int >= 1, got {n!r}")


# ============================================================================
# 2. RESULT MODEL
# ============================================================================


@dataclass(frozen=True)
class DecayCapResultV01:
    schema_version: str
    cluster_id: str
    decision_id: str
    lifecycle_status: str                 # Stage 6 original (kept as-is)
    effective_lifecycle_status: str       # after the downgrade-only cap
    cap_applied: bool                     # True only if the status was lowered
    cap_reason: Optional[str]             # None when not lowered
    low_decay_streak: bool                # streak condition met (even if no-op)
    recent_decay_factors: Tuple[Optional[float], ...] = field(default_factory=tuple)
    decay_threshold: float = DEFAULT_DECAY_THRESHOLD
    consecutive_required: int = DEFAULT_CONSECUTIVE_REQUIRED
    history_events_considered: int = 0


# ============================================================================
# 3. CORE POLICY (pure)
# ============================================================================


def _as_decay(value: Any) -> Optional[float]:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if math.isnan(value):
        return None
    return float(value)


def recent_decay_factors(
    history: Sequence[Any], cluster_id: str, n: int
) -> Tuple[Optional[float], ...]:
    """decay_factor of the last ``n`` events for ``cluster_id`` (oldest first).

    History is read structurally: each event needs ``cluster_id`` and
    ``decay_factor`` (attribute or dict key). Order is the stored order.
    """
    def _get(ev: Any, name: str) -> Any:
        if isinstance(ev, dict):
            return ev.get(name)
        return getattr(ev, name, None)

    matching = [e for e in history if _get(e, "cluster_id") == cluster_id]
    window = matching[-n:] if n > 0 else []
    return tuple(_as_decay(_get(e, "decay_factor")) for e in window)


def is_low_decay_streak(
    decays: Sequence[Optional[float]], config: DecayCapConfigV01
) -> bool:
    if len(decays) < config.consecutive_required:
        return False
    return all(d is not None and d < config.decay_threshold for d in decays)


def cap_lifecycle_status(status: str, low_decay_streak: bool) -> str:
    """Downgrade-only: lower to WATCHING if above it and the streak holds."""
    if low_decay_streak and status in CAPPABLE_STATUSES:
        return CAP_STATUS
    return status


# ============================================================================
# 4. OVERLAY
# ============================================================================


class DecayCapOverlayV01:
    """Applies the history-aware low-decay cap. Never raises a status."""

    def __init__(self, config: Optional[DecayCapConfigV01] = None) -> None:
        self.config = config or DecayCapConfigV01()

    def apply(
        self,
        lifecycle: Any,
        history: Sequence[Any],
        *,
        cluster_id: Optional[str] = None,
    ) -> DecayCapResultV01:
        """``lifecycle`` is a Stage 6 LifecycleResult (duck-typed), a dict with
        ``lifecycle_status``, or a plain status string. ``history`` is a sequence
        of Stage 9 events (or dicts). ``cluster_id`` overrides the lifecycle's own.
        """
        if isinstance(lifecycle, str):
            status, own_cluster, decision_id = lifecycle, "", ""
        elif isinstance(lifecycle, dict):
            status = str(lifecycle.get("lifecycle_status", ""))
            own_cluster = str(lifecycle.get("cluster_id", "") or "")
            decision_id = str(lifecycle.get("decision_id", "") or "")
        else:
            status = str(getattr(lifecycle, "lifecycle_status", ""))
            own_cluster = str(getattr(lifecycle, "cluster_id", "") or "")
            decision_id = str(getattr(lifecycle, "decision_id", "") or "")

        cid = cluster_id if cluster_id is not None else own_cluster
        cfg = self.config
        decays = recent_decay_factors(history, cid, cfg.consecutive_required)
        streak = is_low_decay_streak(decays, cfg)
        effective = cap_lifecycle_status(status, streak)
        applied = effective != status

        reason: Optional[str] = None
        if applied:
            shown = ", ".join(f"{d:.3f}" for d in decays if d is not None)
            reason = (
                f"low_decay_streak: last {cfg.consecutive_required} decay_factor "
                f"[{shown}] < {cfg.decay_threshold:g}; capped {status} -> {CAP_STATUS}"
            )

        return DecayCapResultV01(
            schema_version=SCHEMA_VERSION,
            cluster_id=cid,
            decision_id=decision_id,
            lifecycle_status=status,
            effective_lifecycle_status=effective,
            cap_applied=applied,
            cap_reason=reason,
            low_decay_streak=streak,
            recent_decay_factors=decays,
            decay_threshold=float(cfg.decay_threshold),
            consecutive_required=cfg.consecutive_required,
            history_events_considered=len(decays),
        )

    def apply_from_store(
        self,
        lifecycle: Any,
        store: LifecyclePersistenceStoreV01,
        *,
        cluster_id: Optional[str] = None,
        strict: bool = True,
    ) -> DecayCapResultV01:
        return self.apply(lifecycle, store.load_all(strict=strict), cluster_id=cluster_id)


def result_to_dict(result: DecayCapResultV01) -> dict:
    d = asdict(result)
    d["recent_decay_factors"] = list(result.recent_decay_factors)
    return d


# ============================================================================
# 5. CLI (manual trial; cluster_id passed by hand)
# ============================================================================


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5.1 Stage 10: downgrade-only low-decay cap overlay"
    )
    parser.add_argument("--lifecycle-status", required=True,
                        help="Stage 6 lifecycle_status, e.g. STABLE_SOFT")
    parser.add_argument("--cluster-id", required=True)
    parser.add_argument("--decision-id", default="")
    parser.add_argument("--history", default=str(DEFAULT_STORE_PATH),
                        help="Stage 9 append-only JSONL history")
    parser.add_argument("--threshold", type=float, default=DEFAULT_DECAY_THRESHOLD)
    parser.add_argument("--consecutive", type=int, default=DEFAULT_CONSECUTIVE_REQUIRED)
    parser.add_argument("--tolerant", action="store_true",
                        help="skip malformed history lines instead of failing")
    args = parser.parse_args(argv)

    overlay = DecayCapOverlayV01(
        DecayCapConfigV01(args.threshold, args.consecutive)
    )
    result = overlay.apply_from_store(
        {"lifecycle_status": args.lifecycle_status, "decision_id": args.decision_id},
        LifecyclePersistenceStoreV01(args.history),
        cluster_id=args.cluster_id,
        strict=not args.tolerant,
    )
    print(json.dumps(result_to_dict(result), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
