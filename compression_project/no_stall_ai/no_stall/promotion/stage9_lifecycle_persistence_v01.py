"""
stage9_lifecycle_persistence_v01.py
Phase 5.1 - Stage 9: Lifecycle Persistence (RECORD-KEEPER only).

Stages 7+8 produce *transient* run results. Stage 9 turns them into *durable*
history so trends, regressions, and governance changes can be reviewed later. It
is an append-only overlay - a record-keeper, not a judge:

    Stage 7+8 runner result
        -> Stage 9 snapshot (build_event)
        -> append-only JSONL store
        -> lifecycle / decay / governance history (read back by cluster)

Strict non-responsibilities (kept OUT, on purpose):
    - it does NOT change Stage 6 lifecycle logic
    - it does NOT compute or re-derive lifecycle_status / HARD_ELIGIBLE
    - it does NOT apply a low-decay -> WATCHING suppression (that is a future
      history-aware *policy* overlay, deliberately left UNIMPLEMENTED here)
    - no trend analysis, no rollback recommendation, no fuzzy cluster matching
    - no destructive rewrite of the JSONL (append-only)

Decoupling: the store's append/load works on plain events and does NOT import the
Stage 7/8 runner. ``build_event`` reads a run result *structurally* (duck-typed),
so persistence stays usable without pulling in the rest of the promotion stack.

Store path (append-only JSONL, one event per line):
    reports/promotion/lifecycle_history_v01.jsonl
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, List, Optional, Sequence, Tuple

if TYPE_CHECKING:  # hints only; never imported at runtime (keeps Stage 9 decoupled)
    from no_stall.promotion.stage78_composable_runner_v01 import Stage78RunResult

logger = logging.getLogger("stage9_lifecycle_persistence")

SCHEMA_VERSION = "lifecycle_persistence_v01"
DEFAULT_STORE_PATH = Path("reports/promotion/lifecycle_history_v01.jsonl")


# ============================================================================
# 1. EVENT MODEL
# ============================================================================


@dataclass(frozen=True)
class LifecyclePersistenceEventV01:
    schema_version: str
    run_id: str
    timestamp_utc: str
    cluster_id: str
    decision_id: str
    source: str
    source_commit: str
    governance_unlocked: bool
    self_destruction_risk: Optional[float]
    stability_status: Optional[str]
    decay_factor: Optional[float]
    original_signals: Tuple[str, ...] = field(default_factory=tuple)
    enriched_signals: Tuple[str, ...] = field(default_factory=tuple)
    injected_signals: Tuple[str, ...] = field(default_factory=tuple)
    skipped_signals: Tuple[str, ...] = field(default_factory=tuple)
    warnings: Tuple[str, ...] = field(default_factory=tuple)


# ============================================================================
# 2. SNAPSHOT BUILDER (duck-typed; no runtime runner import)
# ============================================================================


def _aggregate_signals(outcomes: Sequence[Any]) -> Tuple[str, ...]:
    """Union of signals across a batch of outcomes (sorted, deduped)."""
    seen: set[str] = set()
    for o in outcomes:
        for s in getattr(o, "signals", []) or []:
            seen.add(str(s))
    return tuple(sorted(seen))


def build_event(
    result: "Stage78RunResult",
    *,
    run_id: Optional[str] = None,
    timestamp_utc: Optional[str] = None,
    source: str = "",
    source_commit: str = "",
    warnings: Sequence[str] = (),
    skipped_signals: Sequence[str] = (),
) -> LifecyclePersistenceEventV01:
    """Project a Stage 7+8 run result into a durable history event.

    Reads ``result`` structurally so this module need not import the runner.
    Signals are aggregated to the cluster level (union across the outcome batch).
    ``skipped_signals``/``warnings`` are carried verbatim from the caller (e.g.
    adapter warnings); Stage 9 does not derive or judge them.
    """
    evaluation = getattr(result, "evaluation", None)
    return LifecyclePersistenceEventV01(
        schema_version=SCHEMA_VERSION,
        run_id=run_id or uuid.uuid4().hex,
        timestamp_utc=timestamp_utc or datetime.now(timezone.utc).isoformat(),
        cluster_id=getattr(result, "cluster_id", ""),
        decision_id=getattr(result, "decision_id", ""),
        source=source,
        source_commit=source_commit,
        governance_unlocked=bool(getattr(result, "governance_unlocked", False)),
        self_destruction_risk=(
            getattr(evaluation, "self_destruction_risk", None)
            if evaluation is not None else None
        ),
        stability_status=(
            getattr(evaluation, "stability_status", None)
            if evaluation is not None else None
        ),
        decay_factor=getattr(result, "decay_factor", None),
        original_signals=_aggregate_signals(getattr(result, "original_outcomes", ())),
        enriched_signals=_aggregate_signals(getattr(result, "enriched_outcomes", ())),
        injected_signals=tuple(getattr(result, "injected_tokens", ()) or ()),
        skipped_signals=tuple(skipped_signals),
        warnings=tuple(warnings),
    )


# ============================================================================
# 3. SERIALIZATION
# ============================================================================

_TUPLE_FIELDS = (
    "original_signals", "enriched_signals",
    "injected_signals", "skipped_signals", "warnings",
)


def event_to_dict(event: LifecyclePersistenceEventV01) -> dict:
    return {
        "schema_version": event.schema_version,
        "run_id": event.run_id,
        "timestamp_utc": event.timestamp_utc,
        "cluster_id": event.cluster_id,
        "decision_id": event.decision_id,
        "source": event.source,
        "source_commit": event.source_commit,
        "governance_unlocked": event.governance_unlocked,
        "self_destruction_risk": event.self_destruction_risk,
        "stability_status": event.stability_status,
        "decay_factor": event.decay_factor,
        "original_signals": list(event.original_signals),
        "enriched_signals": list(event.enriched_signals),
        "injected_signals": list(event.injected_signals),
        "skipped_signals": list(event.skipped_signals),
        "warnings": list(event.warnings),
    }


def event_from_dict(data: dict) -> LifecyclePersistenceEventV01:
    kwargs: dict[str, Any] = {
        "schema_version": data.get("schema_version", SCHEMA_VERSION),
        "run_id": data.get("run_id", ""),
        "timestamp_utc": data.get("timestamp_utc", ""),
        "cluster_id": data.get("cluster_id", ""),
        "decision_id": data.get("decision_id", ""),
        "source": data.get("source", ""),
        "source_commit": data.get("source_commit", ""),
        "governance_unlocked": bool(data.get("governance_unlocked", False)),
        "self_destruction_risk": data.get("self_destruction_risk"),
        "stability_status": data.get("stability_status"),
        "decay_factor": data.get("decay_factor"),
    }
    for f in _TUPLE_FIELDS:
        kwargs[f] = tuple(data.get(f, []) or [])
    return LifecyclePersistenceEventV01(**kwargs)


# ============================================================================
# 4. APPEND-ONLY STORE
# ============================================================================


class LifecyclePersistenceStoreV01:
    """Append-only JSONL history of lifecycle events. RECORD-KEEPER only."""

    def __init__(self, path: str | Path = DEFAULT_STORE_PATH) -> None:
        self.path = Path(path)

    def append(self, event: LifecyclePersistenceEventV01) -> None:
        """Append one event. Creates parent dirs; never rewrites existing rows."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(event_to_dict(event), ensure_ascii=False)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

    def load_all(
        self, *, strict: bool = True
    ) -> Tuple[LifecyclePersistenceEventV01, ...]:
        """Read every event in order.

        strict=True (default): a malformed line raises. strict=False: malformed
        lines are skipped with a logged warning (CLI / experiment convenience).
        """
        if not self.path.exists():
            return ()
        events: List[LifecyclePersistenceEventV01] = []
        with self.path.open(encoding="utf-8") as fh:
            for lineno, raw in enumerate(fh, start=1):
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError:
                    if strict:
                        raise
                    logger.warning(
                        "skipping malformed lifecycle history line %d in %s",
                        lineno, self.path,
                    )
                    continue
                events.append(event_from_dict(data))
        return tuple(events)

    def load_by_cluster(
        self, cluster_id: str, *, strict: bool = True
    ) -> Tuple[LifecyclePersistenceEventV01, ...]:
        return tuple(
            e for e in self.load_all(strict=strict) if e.cluster_id == cluster_id
        )
