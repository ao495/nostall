"""Tests for cluster_map_writer_v01 + the adapter's pattern_hash-first lookup.

Covers:
  1. promoted (HARD/SOFT) clusters map every member pattern_hash -> cluster_id
  2. OBSERVE / REJECT decisions write nothing
  3. a hash claimed by two clusters is a conflict and stays unmapped
  4. nodes without pattern_hashes / clusters missing from the network warn
  5. store: snapshot replace (no stale ids after renumbering), source network
     recorded, reassign/drop warnings, conflict removal, missing file
  6. adapter: pattern_hash beats operation_name (multi-cluster operation)
  7. adapter: from_cluster_map_file reads the written map; missing file is empty
  8. unmapped record -> UNKNOWN_CLUSTER + warning, carried into Stage 9 event
  9. CLI writes the file from Stage 2/3 report JSON
 10. frozen Stage 1-7 modules are not imported by the writer
"""

from __future__ import annotations

import json
from pathlib import Path

from no_stall.promotion.cluster_map_writer_v01 import (
    SCHEMA_VERSION,
    ClusterMapStoreV01,
    build_cluster_map,
    load_cluster_map,
    main,
    record_promotions,
)
from no_stall.promotion.phase7c_trust_adapter_v01 import (
    UNKNOWN_CLUSTER,
    Phase7CTrustAdapterV01,
)
from no_stall.promotion.stage9_lifecycle_persistence_v01 import build_event

TS = "2026-12-09T00:00:00+00:00"

CLUSTERS = [
    {"cluster_id": "cluster_00", "node_ids": ["JSON", "Retry"]},
    {"cluster_id": "cluster_01", "node_ids": ["Encoding"]},
    {"cluster_id": "cluster_02", "node_ids": ["Join"]},
]
MEMBERS = {
    "JSON": ["h_json_a", "h_json_b"],
    "Retry": ["h_retry"],
    "Encoding": ["h_enc"],
    "Join": ["h_join"],
}


def _decision(cid, ptype, did=None):
    return {"decision_id": did or f"d_{cid}", "cluster_id": cid, "promotion_type": ptype}


class _ObjDecision:
    def __init__(self, cid, ptype):
        self.decision_id = f"d_{cid}"
        self.cluster_id = cid
        self.promotion_type = ptype


class _Record:
    def __init__(self, operation_name, pattern_hash):
        self.operation_name = operation_name
        self.pattern_hash = pattern_hash
        self.decay_factor = 0.9


# 1 -------------------------------------------------------------------------
def test_promoted_clusters_map_all_member_hashes():
    res = build_cluster_map(
        [_decision("cluster_00", "SOFT"), _ObjDecision("cluster_01", "HARD")],
        CLUSTERS, MEMBERS,
    )
    assert res.as_map() == {
        "h_json_a": "cluster_00",
        "h_json_b": "cluster_00",
        "h_retry": "cluster_00",
        "h_enc": "cluster_01",
    }
    assert res.conflicts == ()
    entry = next(e for e in res.entries if e.pattern_hash == "h_retry")
    assert entry.node_id == "Retry" and entry.decision_id == "d_cluster_00"


# 2 -------------------------------------------------------------------------
def test_non_promoted_decisions_write_nothing():
    res = build_cluster_map(
        [_decision("cluster_00", "OBSERVE"), _decision("cluster_01", "REJECT")],
        CLUSTERS, MEMBERS,
    )
    assert res.as_map() == {}


def test_promoted_types_configurable():
    res = build_cluster_map(
        [_decision("cluster_02", "OBSERVE")], CLUSTERS, MEMBERS,
        promoted_types=("OBSERVE",),
    )
    assert res.as_map() == {"h_join": "cluster_02"}


# 3 -------------------------------------------------------------------------
def test_hash_in_two_clusters_is_conflict_and_unmapped():
    members = dict(MEMBERS, Encoding=["h_enc", "h_retry"])
    res = build_cluster_map(
        [_decision("cluster_00", "SOFT"), _decision("cluster_01", "SOFT")],
        CLUSTERS, members,
    )
    assert "h_retry" not in res.as_map()
    assert res.conflicts == ("h_retry",)
    assert any("h_retry" in w for w in res.warnings)


# 4 -------------------------------------------------------------------------
def test_missing_members_and_unknown_cluster_warn():
    res = build_cluster_map(
        [_decision("cluster_00", "SOFT"), _decision("cluster_99", "HARD")],
        CLUSTERS, {"JSON": ["h_json_a"]},
    )
    assert res.as_map() == {"h_json_a": "cluster_00"}
    assert any("'Retry'" in w for w in res.warnings)
    assert any("cluster_99" in w for w in res.warnings)


# 5 -------------------------------------------------------------------------
def test_store_write_and_load(tmp_path):
    path = tmp_path / "promotion" / "cluster_map.json"
    res, warnings = record_promotions(
        [_decision("cluster_00", "SOFT")], CLUSTERS, MEMBERS,
        path=path, timestamp_utc=TS,
    )
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["schema_version"] == SCHEMA_VERSION
    assert doc["entries"]["h_retry"] == {
        "cluster_id": "cluster_00",
        "decision_id": "d_cluster_00",
        "promotion_type": "SOFT",
        "node_id": "Retry",
        "updated_at_utc": TS,
    }
    assert load_cluster_map(path) == res.as_map()
    assert not list(path.parent.glob("*.tmp"))


def test_store_replaces_map_and_warns_on_reassign(tmp_path):
    path = tmp_path / "map.json"
    record_promotions([_decision("cluster_01", "SOFT")], CLUSTERS, MEMBERS, path=path)
    moved = [{"cluster_id": "cluster_05", "node_ids": ["Encoding"]}]
    _, warnings = record_promotions(
        [_decision("cluster_05", "HARD")], moved, MEMBERS, path=path
    )
    assert load_cluster_map(path) == {"h_enc": "cluster_05"}
    assert any("reassigned" in w for w in warnings)
    assert any("network changed" in w for w in warnings)


def test_rebuild_renumbering_does_not_leave_stale_ids(tmp_path):
    """Stage 2 renumbers clusters by size: A was cluster_00, after a rebuild B is
    cluster_00 (SOFT) and A is cluster_01 (OBSERVE). A must NOT stay mapped to
    cluster_00, or the adapter would route A's signals to B's cluster."""
    path = tmp_path / "map.json"
    members = {"A": ["h_a"], "B": ["h_b"]}
    first = [{"cluster_id": "cluster_00", "node_ids": ["A"]}]
    record_promotions([_decision("cluster_00", "SOFT")], first, members, path=path)
    assert load_cluster_map(path) == {"h_a": "cluster_00"}

    rebuilt = [
        {"cluster_id": "cluster_00", "node_ids": ["B"]},
        {"cluster_id": "cluster_01", "node_ids": ["A"]},
    ]
    _, warnings = record_promotions(
        [_decision("cluster_00", "SOFT"), _decision("cluster_01", "OBSERVE")],
        rebuilt, members, path=path,
    )
    assert load_cluster_map(path) == {"h_b": "cluster_00"}
    assert any("'h_a' dropped" in w for w in warnings)

    adapter = Phase7CTrustAdapterV01.from_cluster_map_file(path)
    res = adapter.adapt(_Record("op", "h_a"))
    assert res.cluster_id == UNKNOWN_CLUSTER
    assert any("unresolved" in w for w in res.warnings)


def test_file_records_source_network(tmp_path):
    path = tmp_path / "map.json"
    res, _ = record_promotions(
        [_decision("cluster_00", "SOFT")], CLUSTERS, MEMBERS, path=path
    )
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert doc["network_fingerprint"] == res.network_fingerprint
    assert len(doc["network_fingerprint"]) == 16
    assert doc["network_clusters"]["cluster_00"] == ["JSON", "Retry"]
    # same layout -> same fingerprint regardless of input order
    again = build_cluster_map([], list(reversed(CLUSTERS)), MEMBERS)
    assert again.network_fingerprint == res.network_fingerprint


def test_same_network_rewrite_has_no_change_warnings(tmp_path):
    path = tmp_path / "map.json"
    args = ([_decision("cluster_00", "SOFT")], CLUSTERS, MEMBERS)
    record_promotions(*args, path=path)
    _, warnings = record_promotions(*args, path=path)
    assert warnings == ()


def test_store_drops_hash_that_becomes_conflict(tmp_path):
    path = tmp_path / "map.json"
    record_promotions([_decision("cluster_00", "SOFT")], CLUSTERS, MEMBERS, path=path)
    members = dict(MEMBERS, Encoding=["h_retry"])
    _, warnings = record_promotions(
        [_decision("cluster_00", "SOFT"), _decision("cluster_01", "SOFT")],
        CLUSTERS, members, path=path,
    )
    assert "h_retry" not in load_cluster_map(path)
    assert any("'h_retry' dropped" in w for w in warnings)


def test_missing_file_loads_empty(tmp_path):
    assert load_cluster_map(tmp_path / "nope.json") == {}


def test_malformed_file_raises(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"entries": []}', encoding="utf-8")
    try:
        ClusterMapStoreV01(path).load_map()
    except ValueError:
        return
    raise AssertionError("expected ValueError")


# 6 -------------------------------------------------------------------------
def test_adapter_prefers_pattern_hash_over_operation_name():
    # retry_guard is realized by patterns in two clusters; only the hash knows.
    cmap = {"retry_guard": "cluster_00", "h_retry_b": "cluster_01"}
    a = Phase7CTrustAdapterV01()
    res = a.adapt(_Record("retry_guard", "h_retry_b"), cluster_map=cmap)
    assert res.cluster_id == "cluster_01"
    # operation_name still works as a fallback when the hash is not mapped
    res2 = a.adapt(_Record("retry_guard", "h_other"), cluster_map=cmap)
    assert res2.cluster_id == "cluster_00"


# 7 -------------------------------------------------------------------------
def test_adapter_from_cluster_map_file(tmp_path):
    path = tmp_path / "map.json"
    record_promotions(
        [_decision("cluster_00", "SOFT"), _decision("cluster_01", "HARD")],
        CLUSTERS, MEMBERS, path=path,
    )
    adapter = Phase7CTrustAdapterV01.from_cluster_map_file(path)
    assert adapter.adapt(_Record("op", "h_retry")).cluster_id == "cluster_00"
    assert adapter.adapt(_Record("op", "h_enc")).cluster_id == "cluster_01"
    out = adapter.adapt_many([_Record("op", "h_json_b"), _Record("op", "h_enc")])
    assert [r.cluster_id for r in out] == ["cluster_00", "cluster_01"]
    # explicit override still wins over the file
    assert adapter.adapt(_Record("op", "h_enc"), cluster_id="x").cluster_id == "x"


def test_adapter_from_missing_file_is_empty(tmp_path):
    adapter = Phase7CTrustAdapterV01.from_cluster_map_file(tmp_path / "none.json")
    assert adapter.adapt(_Record("op", "h_enc")).cluster_id == UNKNOWN_CLUSTER


# 8 -------------------------------------------------------------------------
def test_unmapped_record_unknown_and_warning_reaches_stage9(tmp_path):
    path = tmp_path / "map.json"
    record_promotions([_decision("cluster_00", "SOFT")], CLUSTERS, MEMBERS, path=path)
    adapted = Phase7CTrustAdapterV01.from_cluster_map_file(path).adapt(
        _Record("op", "h_not_promoted")
    )
    assert adapted.cluster_id == UNKNOWN_CLUSTER
    assert any("unresolved" in w for w in adapted.warnings)

    class _Result:
        cluster_id = adapted.cluster_id
        decision_id = ""
        evaluation = None
        decay_factor = adapted.decay_factor
        original_outcomes = ()
        enriched_outcomes = ()
        injected_tokens = ()

    event = build_event(_Result(), warnings=adapted.warnings)
    assert event.cluster_id == UNKNOWN_CLUSTER
    assert event.warnings == adapted.warnings


# 9 -------------------------------------------------------------------------
def test_cli_writes_map(tmp_path, capsys):
    decisions = tmp_path / "decisions.json"
    network = tmp_path / "network.json"
    members = tmp_path / "members.json"
    out = tmp_path / "out" / "map.json"
    decisions.write_text(json.dumps({"decisions": [_decision("cluster_00", "SOFT")]}))
    network.write_text(json.dumps({"clusters": CLUSTERS}))
    members.write_text(json.dumps(MEMBERS))
    rc = main([
        "--decisions", str(decisions), "--network", str(network),
        "--members", str(members), "--out", str(out),
    ])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["mapped"] == 3
    assert load_cluster_map(out)["h_json_a"] == "cluster_00"


# 10 ------------------------------------------------------------------------
def test_writer_does_not_import_frozen_stages():
    src = (
        Path(__file__).resolve().parents[1]
        / "no_stall" / "promotion" / "cluster_map_writer_v01.py"
    ).read_text(encoding="utf-8")
    import_lines = [
        ln for ln in src.splitlines() if ln.startswith(("import ", "from "))
    ]
    assert not any("no_stall" in ln for ln in import_lines)
