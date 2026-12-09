"""
phase7c_trust_adapter_v01.py
Phase 5.1 - phase7c -> trust-overlay ADAPTER (one-way projection only).

This is the ONLY module that knows phase7c's record shape. It isolates that
knowledge so neither Stage 8 (overlay) nor the Stage 7+8 runner has to. The chain:

    phase7c PatternRecord / dict / audit-like row
        -> Phase7CTrustAdapterV01.adapt()
        -> DegradationSignalsLike  (duck-typed; the contract Stage 8 expects)
        -> Stage 7+8 runner -> Stage 8 overlay -> Stage 5 evaluate

Deliberate decoupling: the adapter does NOT import phase7c. A real phase7c
``PatternRecord`` exposes ``.degradation_signals`` (an object with five booleans)
and ``.decay_factor``; the adapter reads those *structurally* (object attribute OR
dict key), so it absorbs phase7c type drift and stays testable with plain stubs.

Strict non-responsibilities (kept OUT, on purpose):
    - no Stage 5 evaluation, no Stage 8 token injection
    - no HARD/SOFT/WATCH/HOLD judgment
    - no lifecycle persistence
    - no cluster-strength / stability recomputation
    - no fuzzy / alias cluster matching (exact only; see matches_cluster)
    - no interpretation of a record beyond normalizing its trust fields

cluster_id note: a phase7c ``PatternRecord`` has NO cluster_id (only
``pattern_hash`` / ``operation_name``). The promotion cluster association is
therefore supplied by the caller - an explicit ``cluster_id`` or a
``cluster_map``. The map is keyed by pattern_hash first, operation_name second:
one operation can be realized by patterns in several clusters, so pattern_hash
is the only unambiguous key and must win. The map is normally produced at
promotion time by ``cluster_map_writer_v01`` and loaded via
``Phase7CTrustAdapterV01.from_cluster_map_file``. If nothing resolves and the
record carries no cluster_id of its own, the result is UNKNOWN_CLUSTER plus a
warning; the final "does this belong to my decision" call stays with the caller.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple


# ============================================================================
# 1. CONTRACT DTOs
# ============================================================================

# The five phase7c degradation booleans, in the canonical order Stage 8 uses.
DEGRADATION_ATTRS: Tuple[str, ...] = (
    "recovery_latency_increasing",
    "timeout_rate_increasing",
    "rollback_frequency_increasing",
    "pressure_increasing",
    "variance_increasing",
)

UNKNOWN_CLUSTER = "unknown"

# phase7c clamps decay_factor into [0.70, 1.0]; we accept the slightly wider
# [0.0, 1.0] as structurally valid and only warn outside that / non-numeric.
DECAY_MIN = 0.0
DECAY_MAX = 1.0


@dataclass(frozen=True)
class DegradationSignalsLike:
    """Projection DTO matching the duck-typed shape Stage 8 expects.

    NOTE: this is the adapter's *output* projection, NOT phase7c's real
    ``DegradationSignals`` class. Stage 8 reads the five attributes via getattr,
    so this frozen dataclass satisfies the contract without any phase7c import.
    """

    recovery_latency_increasing: bool = False
    timeout_rate_increasing: bool = False
    rollback_frequency_increasing: bool = False
    pressure_increasing: bool = False
    variance_increasing: bool = False


@dataclass(frozen=True)
class Phase7CTrustAdapterResult:
    cluster_id: str
    trust_signals: DegradationSignalsLike
    decay_factor: Optional[float]
    source: str
    missing_fields: Tuple[str, ...] = field(default_factory=tuple)
    warnings: Tuple[str, ...] = field(default_factory=tuple)


# ============================================================================
# 2. STRUCTURAL READERS (dict OR object attribute)
# ============================================================================

_SENTINEL = object()


def _get(record: Any, key: str, default: Any = None) -> Any:
    if isinstance(record, Mapping):
        return record.get(key, default)
    value = getattr(record, key, _SENTINEL)
    return default if value is _SENTINEL else value


def _has(record: Any, key: str) -> bool:
    if isinstance(record, Mapping):
        return key in record
    return hasattr(record, key)


def _degradation_container(record: Any) -> Tuple[Any, bool]:
    """Return (container, nested) where the five booleans live.

    PatternRecord nests them under ``degradation_signals``; a thin dict/audit row
    may carry them at top level. Falls back to the record itself.
    """
    deg = _get(record, "degradation_signals", None)
    if deg is not None:
        return deg, True
    return record, False


# ============================================================================
# 3. ADAPTER
# ============================================================================


class Phase7CTrustAdapterV01:
    """Projects a phase7c-shaped trust record into the Stage 8 contract.

    One-way ADAPT only - no evaluation, no judgment, no persistence.

    ``default_cluster_map`` (e.g. loaded from the promotion-time map file) is
    used when ``adapt`` is called without its own ``cluster_map``.
    """

    def __init__(
        self, default_cluster_map: Optional[Mapping[str, str]] = None
    ) -> None:
        self._default_cluster_map: Dict[str, str] = dict(default_cluster_map or {})

    @classmethod
    def from_cluster_map_file(cls, path: Any = None) -> "Phase7CTrustAdapterV01":
        """Build an adapter that reads the promotion-time cluster map file.

        A missing file yields an empty map (records then fall through to
        their own cluster_id or UNKNOWN_CLUSTER, as before).
        """
        from no_stall.promotion.cluster_map_writer_v01 import (
            DEFAULT_MAP_PATH,
            load_cluster_map,
        )

        return cls(load_cluster_map(path if path is not None else DEFAULT_MAP_PATH))

    def adapt(
        self,
        record: Any,
        *,
        cluster_id: Optional[str] = None,
        cluster_map: Optional[Mapping[str, str]] = None,
    ) -> Phase7CTrustAdapterResult:
        missing: List[str] = []
        warnings: List[str] = []

        # --- degradation booleans ------------------------------------------
        container, _nested = _degradation_container(record)
        signal_kwargs: Dict[str, bool] = {}
        for attr in DEGRADATION_ATTRS:
            if _has(container, attr):
                signal_kwargs[attr] = bool(_get(container, attr, False))
            else:
                signal_kwargs[attr] = False
                missing.append(attr)
        trust_signals = DegradationSignalsLike(**signal_kwargs)

        # --- decay_factor (report passthrough; validated, never judged) -----
        decay_factor = self._read_decay_factor(record, missing, warnings)

        # --- cluster association (caller-supplied resolution) ---------------
        effective_map = cluster_map if cluster_map is not None else (
            self._default_cluster_map or None
        )
        resolved_cluster = self._resolve_cluster(
            record, cluster_id, effective_map, warnings
        )

        # --- provenance label ----------------------------------------------
        op = _get(record, "operation_name", None)
        ph = _get(record, "pattern_hash", None)
        kind = "dict" if isinstance(record, Mapping) else type(record).__name__
        source = f"{kind}:{op or ph or '?'}"

        return Phase7CTrustAdapterResult(
            cluster_id=resolved_cluster,
            trust_signals=trust_signals,
            decay_factor=decay_factor,
            source=source,
            missing_fields=tuple(missing),
            warnings=tuple(warnings),
        )

    def adapt_many(
        self,
        records: Sequence[Any],
        *,
        cluster_map: Optional[Mapping[str, str]] = None,
    ) -> List[Phase7CTrustAdapterResult]:
        return [self.adapt(r, cluster_map=cluster_map) for r in records]

    # ------------------------------------------------------------------ #

    @staticmethod
    def _read_decay_factor(
        record: Any, missing: List[str], warnings: List[str]
    ) -> Optional[float]:
        if not _has(record, "decay_factor"):
            missing.append("decay_factor")
            return None
        raw = _get(record, "decay_factor", None)
        if raw is None:
            return None
        try:
            value = float(raw)
        except (TypeError, ValueError):
            warnings.append(f"decay_factor not numeric ({raw!r}); dropped")
            return None
        if value != value or not (DECAY_MIN <= value <= DECAY_MAX):  # NaN or range
            warnings.append(
                f"decay_factor {value!r} outside [{DECAY_MIN}, {DECAY_MAX}]; dropped"
            )
            return None
        return value

    @staticmethod
    def _resolve_cluster(
        record: Any,
        cluster_id: Optional[str],
        cluster_map: Optional[Mapping[str, str]],
        warnings: List[str],
    ) -> str:
        # 1. explicit caller override
        if cluster_id:
            return cluster_id
        # 2. caller-supplied map keyed by pattern_hash then operation_name
        #    (pattern_hash first: an operation may span several clusters)
        if cluster_map:
            for key in ("pattern_hash", "operation_name"):
                k = _get(record, key, None)
                if k and k in cluster_map:
                    return cluster_map[k]
        # 3. a record that happens to carry its own cluster_id
        own = _get(record, "cluster_id", None)
        if own:
            return own
        # 4. give up, conservatively
        warnings.append(
            "cluster_id unresolved (no override/map/own field); "
            f"defaulted to {UNKNOWN_CLUSTER!r}"
        )
        return UNKNOWN_CLUSTER


# ============================================================================
# 4. THIN HELPER (exact match only; no fuzzy/alias resolution here)
# ============================================================================


def matches_cluster(record_cluster_id: str, expected_cluster_id: str) -> bool:
    """Exact cluster equality. Intentionally trivial - alias/fuzzy resolution is
    a caller concern, kept out of the adapter so it cannot grow too clever."""
    return record_cluster_id == expected_cluster_id
