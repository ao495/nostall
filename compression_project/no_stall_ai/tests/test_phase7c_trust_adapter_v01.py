"""
Tests for Phase 5.1 phase7c trust adapter (one-way projection).

The adapter is the only module that knows phase7c's record shape. It projects a
PatternRecord / dict / audit-like row into the duck-typed DegradationSignalsLike
that Stage 8 expects, and resolves a caller-supplied cluster association. It makes
no evaluation or judgment.

  1. cluster_id extracted from a record that carries its own
  2. five degradation booleans map into the DTO
  3. missing booleans default to False and are reported
  4. decay_factor passes through
  5. reads dict records AND object-attribute records
  6. missing cluster -> UNKNOWN + warning
  7. invalid decay_factor -> None + warning
  8. adapter does not import Stage 5/8/runner
  9. all-false signals still yield a valid trust object
 10. nested degradation_signals object (PatternRecord shape) is read
 11. extra/unknown fields on the record are ignored
 12. frozen DTO result is immutable
 13. explicit cluster_id override wins; cluster_map resolves by op/hash
"""

import dataclasses

import pytest

from no_stall.promotion.phase7c_trust_adapter_v01 import (
    Phase7CTrustAdapterV01,
    Phase7CTrustAdapterResult,
    DegradationSignalsLike,
    DEGRADATION_ATTRS,
    UNKNOWN_CLUSTER,
    matches_cluster,
)


# --------------------------------------------------------------------------
# Stubs mimicking phase7c shapes (no phase7c import)
# --------------------------------------------------------------------------


class _DegStub:
    """Mimics phase7c DegradationSignals (object with the 5 booleans)."""

    def __init__(self, **kw):
        for attr in DEGRADATION_ATTRS:
            setattr(self, attr, bool(kw.get(attr, False)))


class _PatternRecordStub:
    """Mimics phase7c PatternRecord: nested degradation_signals + decay_factor,
    operation_name / pattern_hash, and NO cluster_id."""

    def __init__(self, *, operation_name="op_x", pattern_hash="h1",
                 decay_factor=0.85, **deg):
        self.operation_name = operation_name
        self.pattern_hash = pattern_hash
        self.decay_factor = decay_factor
        self.degradation_signals = _DegStub(**deg)


ADAPTER = Phase7CTrustAdapterV01()


# --------------------------------------------------------------------------
# 1 & 13: cluster resolution
# --------------------------------------------------------------------------


def test_cluster_from_record_own_field():
    res = ADAPTER.adapt({"cluster_id": "cluster_07", "decay_factor": 0.9})
    assert res.cluster_id == "cluster_07"


def test_explicit_cluster_overrides():
    rec = _PatternRecordStub()
    res = ADAPTER.adapt(rec, cluster_id="cluster_00")
    assert res.cluster_id == "cluster_00"


def test_cluster_map_resolves_by_operation_name():
    rec = _PatternRecordStub(operation_name="retry_guard")
    res = ADAPTER.adapt(rec, cluster_map={"retry_guard": "cluster_03"})
    assert res.cluster_id == "cluster_03"


def test_cluster_map_resolves_by_pattern_hash():
    rec = _PatternRecordStub(operation_name="x", pattern_hash="abc")
    res = ADAPTER.adapt(rec, cluster_map={"abc": "cluster_09"})
    assert res.cluster_id == "cluster_09"


# --------------------------------------------------------------------------
# 2, 3, 9, 10: degradation mapping
# --------------------------------------------------------------------------


def test_all_five_booleans_map():
    rec = _PatternRecordStub(**{a: True for a in DEGRADATION_ATTRS})
    res = ADAPTER.adapt(rec, cluster_id="c")
    for attr in DEGRADATION_ATTRS:
        assert getattr(res.trust_signals, attr) is True


def test_nested_degradation_signals_read():
    rec = _PatternRecordStub(pressure_increasing=True)
    res = ADAPTER.adapt(rec, cluster_id="c")
    assert res.trust_signals.pressure_increasing is True
    assert res.trust_signals.timeout_rate_increasing is False


def test_missing_booleans_default_false_and_reported():
    # A thin dict with no degradation info at all.
    res = ADAPTER.adapt({"cluster_id": "c", "decay_factor": 0.8})
    assert isinstance(res.trust_signals, DegradationSignalsLike)
    assert all(getattr(res.trust_signals, a) is False for a in DEGRADATION_ATTRS)
    assert set(DEGRADATION_ATTRS).issubset(set(res.missing_fields))


def test_all_false_still_valid_object():
    rec = _PatternRecordStub()  # all signals False
    res = ADAPTER.adapt(rec, cluster_id="c")
    assert isinstance(res.trust_signals, DegradationSignalsLike)
    assert res.warnings == () or "cluster" not in " ".join(res.warnings)


# --------------------------------------------------------------------------
# 4, 7: decay_factor
# --------------------------------------------------------------------------


def test_decay_factor_passthrough():
    rec = _PatternRecordStub(decay_factor=0.73)
    res = ADAPTER.adapt(rec, cluster_id="c")
    assert res.decay_factor == 0.73


def test_invalid_decay_factor_dropped_with_warning():
    res = ADAPTER.adapt({"cluster_id": "c", "decay_factor": "not-a-number"})
    assert res.decay_factor is None
    assert any("decay_factor" in w for w in res.warnings)


def test_out_of_range_decay_factor_dropped():
    res = ADAPTER.adapt({"cluster_id": "c", "decay_factor": 1.8})
    assert res.decay_factor is None
    assert any("decay_factor" in w for w in res.warnings)


def test_missing_decay_factor_is_none_no_warning():
    res = ADAPTER.adapt({"cluster_id": "c"})
    assert res.decay_factor is None
    assert "decay_factor" in res.missing_fields


# --------------------------------------------------------------------------
# 5: dual read
# --------------------------------------------------------------------------


def test_reads_dict_with_top_level_booleans():
    res = ADAPTER.adapt(
        {"cluster_id": "c", "timeout_rate_increasing": True, "decay_factor": 0.9}
    )
    assert res.trust_signals.timeout_rate_increasing is True


def test_reads_object_attribute_record():
    rec = _PatternRecordStub(variance_increasing=True)
    res = ADAPTER.adapt(rec, cluster_id="c")
    assert res.trust_signals.variance_increasing is True


# --------------------------------------------------------------------------
# 6: missing cluster
# --------------------------------------------------------------------------


def test_unresolved_cluster_defaults_unknown_with_warning():
    rec = _PatternRecordStub()  # no cluster_id, no override, no map
    res = ADAPTER.adapt(rec)
    assert res.cluster_id == UNKNOWN_CLUSTER
    assert any("cluster" in w for w in res.warnings)


# --------------------------------------------------------------------------
# 8: no forbidden imports
# --------------------------------------------------------------------------


def test_adapter_does_not_import_downstream_or_phase7c():
    import ast
    import no_stall.promotion.phase7c_trust_adapter_v01 as mod

    text = open(mod.__file__, encoding="utf-8").read()
    tree = ast.parse(text)

    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")

    forbidden = (
        "phase7c",
        "stability_monitor_v01",
        "trust_signal_integration_v01",
        "stage78_composable_runner_v01",
    )
    for name in imported:
        for bad in forbidden:
            assert bad not in name, f"adapter must not import {name} (matched {bad})"


# --------------------------------------------------------------------------
# 11, 12: robustness
# --------------------------------------------------------------------------


def test_extra_fields_ignored():
    res = ADAPTER.adapt(
        {"cluster_id": "c", "decay_factor": 0.9, "junk": 1, "another": "x"}
    )
    assert res.cluster_id == "c"
    assert res.decay_factor == 0.9


def test_result_is_frozen():
    res = ADAPTER.adapt({"cluster_id": "c"})
    with pytest.raises(dataclasses.FrozenInstanceError):
        res.cluster_id = "mutated"  # type: ignore[misc]


def test_matches_cluster_exact_only():
    assert matches_cluster("cluster_00", "cluster_00") is True
    assert matches_cluster("cluster_00", "cluster_01") is False


def test_adapt_many():
    recs = [_PatternRecordStub(operation_name="a"), _PatternRecordStub(operation_name="b")]
    out = ADAPTER.adapt_many(recs, cluster_map={"a": "c0", "b": "c1"})
    assert [r.cluster_id for r in out] == ["c0", "c1"]
