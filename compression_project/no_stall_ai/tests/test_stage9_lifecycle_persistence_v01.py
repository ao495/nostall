"""
Tests for Phase 5.1 Stage 9: Lifecycle Persistence (record-keeper).

Stage 9 only records: it builds a durable event from a Stage 7+8 run result and
appends it to an append-only JSONL history. It never re-derives lifecycle status,
never applies a low-decay suppression policy, never rewrites existing rows.

  1. build_event snapshots a run result
  2. append writes JSONL; load reads it back
  3. multiple events preserve order
  4. load_by_cluster filters
  5. event carries schema_version
  6. original/enriched/injected/skipped signals persisted
  7. decay_factor persisted (recorded, not used to judge)
  8. governance_unlocked persisted
  9. self_destruction_risk persisted
 10. warnings persisted
 11. malformed line fails in strict mode
 12. malformed line skipped in tolerant mode
 13. append-only: existing rows survive a second append
 14. store append/load works without importing Stage 6/7/8
 15. append creates missing parent directory
 16. round-trip event_to_dict/event_from_dict is stable
"""

import json

import pytest

from no_stall.promotion.stage9_lifecycle_persistence_v01 import (
    LifecyclePersistenceEventV01,
    LifecyclePersistenceStoreV01,
    build_event,
    event_to_dict,
    event_from_dict,
    SCHEMA_VERSION,
)


# --------------------------------------------------------------------------
# Lightweight duck-typed run-result stub (NO runner import)
# --------------------------------------------------------------------------


class _Outcome:
    def __init__(self, signals):
        self.signals = list(signals)


class _Eval:
    def __init__(self, status, risk):
        self.stability_status = status
        self.self_destruction_risk = risk


class _RunResult:
    def __init__(
        self, *, cluster_id="cluster_00", decision_id="promotion_cluster_00",
        governance_unlocked=False, status="DEGRADED", risk=0.6, decay_factor=0.78,
        original=None, enriched=None, injected=(),
    ):
        self.cluster_id = cluster_id
        self.decision_id = decision_id
        self.governance_unlocked = governance_unlocked
        self.evaluation = _Eval(status, risk)
        self.decay_factor = decay_factor
        self.original_outcomes = original or [_Outcome([]), _Outcome([])]
        self.enriched_outcomes = enriched or [
            _Outcome(["degradation_pressure"]), _Outcome(["degradation_pressure"])
        ]
        self.injected_tokens = tuple(injected)


def _store(tmp_path, name="lifecycle_history_v01.jsonl"):
    return LifecyclePersistenceStoreV01(tmp_path / "reports" / "promotion" / name)


# --------------------------------------------------------------------------
# 1, 5-10: snapshot content
# --------------------------------------------------------------------------


def test_build_event_snapshots_result():
    result = _RunResult(injected=("degradation_pressure",))
    ev = build_event(result, source="unit", source_commit="abc123",
                     warnings=("cluster unresolved",), skipped_signals=("x",))
    assert ev.schema_version == SCHEMA_VERSION
    assert ev.cluster_id == "cluster_00"
    assert ev.decision_id == "promotion_cluster_00"
    assert ev.governance_unlocked is False
    assert ev.self_destruction_risk == 0.6
    assert ev.stability_status == "DEGRADED"
    assert ev.decay_factor == 0.78
    assert ev.injected_signals == ("degradation_pressure",)
    assert ev.enriched_signals == ("degradation_pressure",)
    assert ev.original_signals == ()
    assert ev.warnings == ("cluster unresolved",)
    assert ev.skipped_signals == ("x",)
    assert ev.run_id  # auto-generated


# --------------------------------------------------------------------------
# 2, 3: append + load + order
# --------------------------------------------------------------------------


def test_append_and_load(tmp_path):
    store = _store(tmp_path)
    ev = build_event(_RunResult(), run_id="r1", timestamp_utc="t1")
    store.append(ev)
    loaded = store.load_all()
    assert len(loaded) == 1
    assert loaded[0].run_id == "r1"


def test_multiple_events_preserve_order(tmp_path):
    store = _store(tmp_path)
    for i in range(3):
        store.append(build_event(_RunResult(), run_id=f"r{i}", timestamp_utc=f"t{i}"))
    assert [e.run_id for e in store.load_all()] == ["r0", "r1", "r2"]


# --------------------------------------------------------------------------
# 4: filter by cluster
# --------------------------------------------------------------------------


def test_load_by_cluster(tmp_path):
    store = _store(tmp_path)
    store.append(build_event(_RunResult(cluster_id="cluster_00"), run_id="a"))
    store.append(build_event(_RunResult(cluster_id="cluster_01"), run_id="b"))
    store.append(build_event(_RunResult(cluster_id="cluster_00"), run_id="c"))
    got = store.load_by_cluster("cluster_00")
    assert [e.run_id for e in got] == ["a", "c"]


# --------------------------------------------------------------------------
# 11, 12: strict vs tolerant
# --------------------------------------------------------------------------


def test_malformed_line_strict_raises(tmp_path):
    store = _store(tmp_path)
    store.append(build_event(_RunResult(), run_id="ok"))
    with store.path.open("a", encoding="utf-8") as fh:
        fh.write("{not valid json\n")
    with pytest.raises(json.JSONDecodeError):
        store.load_all(strict=True)


def test_malformed_line_tolerant_skips(tmp_path):
    store = _store(tmp_path)
    store.append(build_event(_RunResult(), run_id="ok"))
    with store.path.open("a", encoding="utf-8") as fh:
        fh.write("{not valid json\n")
    loaded = store.load_all(strict=False)
    assert [e.run_id for e in loaded] == ["ok"]


# --------------------------------------------------------------------------
# 13: append-only
# --------------------------------------------------------------------------


def test_append_only_preserves_existing(tmp_path):
    store = _store(tmp_path)
    store.append(build_event(_RunResult(), run_id="first"))
    store.append(build_event(_RunResult(), run_id="second"))
    runs = [e.run_id for e in store.load_all()]
    assert runs == ["first", "second"]


# --------------------------------------------------------------------------
# 14: no downstream import needed
# --------------------------------------------------------------------------


def test_store_module_does_not_runtime_import_runner():
    import ast
    import no_stall.promotion.stage9_lifecycle_persistence_v01 as mod

    tree = ast.parse(open(mod.__file__, encoding="utf-8").read())

    # Collect imports guarded by `if TYPE_CHECKING:` - those are NOT runtime
    # imports and must be excluded from the check.
    type_only: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            test = node.test
            if isinstance(test, ast.Name) and test.id == "TYPE_CHECKING":
                for child in ast.walk(node):
                    if isinstance(child, (ast.Import, ast.ImportFrom)):
                        type_only.add(id(child))

    runtime_imports: list[str] = []
    for node in ast.walk(tree):
        if id(node) in type_only:
            continue
        if isinstance(node, ast.Import):
            runtime_imports.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            runtime_imports.append(node.module or "")
    forbidden = (
        "stage78_composable_runner_v01",
        "stability_monitor_v01",
        "trust_signal_integration_v01",
        "outcome_collector_v01",
    )
    for name in runtime_imports:
        assert not any(bad in name for bad in forbidden), f"unexpected import {name}"


# --------------------------------------------------------------------------
# 15: parent dir creation
# --------------------------------------------------------------------------


def test_append_creates_parent_dir(tmp_path):
    nested = tmp_path / "a" / "b" / "c" / "history.jsonl"
    store = LifecyclePersistenceStoreV01(nested)
    assert not nested.parent.exists()
    store.append(build_event(_RunResult(), run_id="r"))
    assert nested.exists()
    assert len(store.load_all()) == 1


def test_load_missing_path_returns_empty(tmp_path):
    store = LifecyclePersistenceStoreV01(tmp_path / "nope.jsonl")
    assert store.load_all() == ()


# --------------------------------------------------------------------------
# 16: serialization round-trip
# --------------------------------------------------------------------------


def test_round_trip_serialization():
    ev = build_event(
        _RunResult(injected=("degradation_pressure", "retry_excess")),
        run_id="r", timestamp_utc="t", source="s", source_commit="c",
        warnings=("w1",), skipped_signals=("sk",),
    )
    restored = event_from_dict(event_to_dict(ev))
    assert restored == ev
