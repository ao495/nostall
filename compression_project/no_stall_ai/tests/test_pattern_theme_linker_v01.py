"""Tests for pattern_theme_linker_v01 (automatic theme node -> pattern_hash link).

Covers:
  1. operation_name / step_sequence / metadata text link to the Stage 1 theme
  2. identifier sub-parts (retry_backoff, factory:json_validate) count as tokens
  3. a pattern matching two themes is ambiguous and left unlinked
  4. a pattern matching no theme is reported as unmatched
  5. node_ids restrict candidates to the current network
  6. manual overrides win over automatic links
  7. loading phase7c snapshot / pattern_registry.json shapes
  8. end to end: records -> links -> cluster map file -> adapter
  9. CLI with --records (auto) and --members (manual override)
"""

from __future__ import annotations

import json

from no_stall.promotion.cluster_map_writer_v01 import (
    load_cluster_map,
    main,
    record_promotions,
)
from no_stall.promotion.evidence_convergence_v01 import DEFAULT_THEMES, PatternTheme
from no_stall.promotion.pattern_theme_linker_v01 import (
    link_patterns_to_themes,
    load_records,
    record_tokens,
    records_from_document,
)
from no_stall.promotion.phase7c_trust_adapter_v01 import (
    UNKNOWN_CLUSTER,
    Phase7CTrustAdapterV01,
)

RETRY = "Retry_Backoff_Strategy"
JSON_T = "JSON_Schema_Error_Handling"
ENC = "Encoding_Robustness"


class _PatternRecord:
    def __init__(self, pattern_hash, operation_name):
        self.pattern_hash = pattern_hash
        self.operation_name = operation_name
        self.decay_factor = 0.9


# 1 -------------------------------------------------------------------------
def test_links_by_operation_steps_and_metadata():
    records = [
        _PatternRecord("h_retry", "retry network call with exponential backoff"),
        {"pattern_hash": "h_json", "step_sequence": ["parse json", "validate schema"]},
        {"pattern_hash": "h_enc", "metadata": {"factory_operation": "fix utf-8 encoding"}},
    ]
    res = link_patterns_to_themes(records)
    assert res.auto_linked == {"h_enc": ENC, "h_json": JSON_T, "h_retry": RETRY}
    assert res.as_members()[RETRY] == ["h_retry"]
    assert res.unmatched == () and res.ambiguous == {}


# 2 -------------------------------------------------------------------------
def test_identifier_subparts_are_tokens():
    from no_stall.promotion.evidence_convergence_v01 import tokenize

    toks = record_tokens({"operation_name": "factory:json_validate"}, tokenize)
    assert {"json", "validate"} <= set(toks)
    res = link_patterns_to_themes([{"pattern_hash": "h", "operation_name": "retry_backoff"}])
    assert res.auto_linked == {"h": RETRY}


# 3 -------------------------------------------------------------------------
def test_two_theme_match_is_ambiguous():
    # "config recovery" -> Config_Recovery; "json schema" -> JSON_Schema
    rec = {"pattern_hash": "h_both", "operation_name": "config recovery json schema parse"}
    res = link_patterns_to_themes([rec])
    assert res.auto_linked == {}
    assert set(res.ambiguous["h_both"]) == {"Config_Recovery_Robustness", JSON_T}
    assert any("h_both" in w for w in res.warnings)


# 4 -------------------------------------------------------------------------
def test_no_match_is_unmatched():
    res = link_patterns_to_themes([{"pattern_hash": "h_pkg", "operation_name": "package_check"}])
    assert res.unmatched == ("h_pkg",)
    assert res.links == {}
    assert any("matched no theme" in w for w in res.warnings)


# 5 -------------------------------------------------------------------------
def test_node_ids_restrict_candidates():
    rec = {"pattern_hash": "h_both", "operation_name": "config recovery json schema parse"}
    res = link_patterns_to_themes([rec], node_ids=[JSON_T, RETRY])
    assert res.auto_linked == {"h_both": JSON_T}


def test_custom_themes_and_duplicate_hashes():
    themes = [PatternTheme(name="Custom", keywords=("alpha", "beta"), min_hits=2)]
    recs = [
        {"pattern_hash": "h", "operation_name": "alpha beta"},
        {"pattern_hash": "h", "operation_name": "unrelated"},
    ]
    res = link_patterns_to_themes(recs, themes=themes)
    assert res.auto_linked == {"h": "Custom"}


# 6 -------------------------------------------------------------------------
def test_manual_override_wins():
    recs = [{"pattern_hash": "h_retry", "operation_name": "retry with backoff"}]
    res = link_patterns_to_themes(recs, overrides={ENC: ["h_retry", "h_extra"]})
    assert res.auto_linked == {}
    assert res.manual_linked == {"h_extra": ENC, "h_retry": ENC}
    assert res.as_members() == {ENC: ["h_extra", "h_retry"]}


def test_manual_conflict_keeps_first():
    res = link_patterns_to_themes([], overrides={ENC: ["h"], RETRY: ["h"]})
    assert res.manual_linked == {"h": ENC}
    assert any("both" in w for w in res.warnings)


# 7 -------------------------------------------------------------------------
def test_records_from_phase7c_snapshot_and_registry(tmp_path):
    snap = {"patterns": {"h1": {"operation_name": "retry backoff", "pattern_hash": "h1"},
                         "h2": {"operation_name": "x"}}}
    reg = {"patterns": [{"pattern_hash": "h3", "step_sequence": ["s"]}, {"category": "x"}],
           "good_patterns": []}
    assert [r["pattern_hash"] for r in records_from_document(snap)] == ["h1", "h2"]
    assert [r["pattern_hash"] for r in records_from_document(reg)] == ["h3"]
    assert [r["pattern_hash"] for r in records_from_document([{"pattern_hash": "h4"}])] == ["h4"]
    path = tmp_path / "snap.json"
    path.write_text(json.dumps(snap), encoding="utf-8")
    assert len(load_records(path)) == 2


# 8 -------------------------------------------------------------------------
def test_end_to_end_records_to_adapter(tmp_path):
    clusters = [
        {"cluster_id": "cluster_00", "node_ids": [JSON_T, RETRY]},
        {"cluster_id": "cluster_01", "node_ids": [ENC]},
    ]
    decisions = [
        {"decision_id": "d0", "cluster_id": "cluster_00", "promotion_type": "SOFT"},
        {"decision_id": "d1", "cluster_id": "cluster_01", "promotion_type": "OBSERVE"},
    ]
    records = [
        _PatternRecord("h_retry", "retry with exponential backoff"),
        _PatternRecord("h_json", "json schema validate"),
        _PatternRecord("h_enc", "utf-8 encoding console"),
        _PatternRecord("h_pkg", "package_check"),
    ]
    link = link_patterns_to_themes(
        records, node_ids=[n for c in clusters for n in c["node_ids"]]
    )
    path = tmp_path / "map.json"
    record_promotions(decisions, clusters, link.as_members(), path=path)
    assert load_cluster_map(path) == {"h_json": "cluster_00", "h_retry": "cluster_00"}

    adapter = Phase7CTrustAdapterV01.from_cluster_map_file(path)
    out = adapter.adapt_many(records)
    assert [r.cluster_id for r in out] == [
        "cluster_00", "cluster_00", UNKNOWN_CLUSTER, UNKNOWN_CLUSTER,
    ]


# 9 -------------------------------------------------------------------------
def test_cli_records_and_manual_override(tmp_path, capsys):
    decisions = tmp_path / "d.json"
    network = tmp_path / "n.json"
    records = tmp_path / "r.json"
    members = tmp_path / "m.json"
    out = tmp_path / "map.json"
    decisions.write_text(json.dumps({"decisions": [
        {"decision_id": "d0", "cluster_id": "cluster_00", "promotion_type": "SOFT"},
    ]}))
    network.write_text(json.dumps({"clusters": [
        {"cluster_id": "cluster_00", "node_ids": [RETRY, JSON_T]},
    ]}))
    records.write_text(json.dumps({"patterns": [
        {"pattern_hash": "h_retry", "step_sequence": ["retry", "backoff"]},
        {"pattern_hash": "h_pkg", "step_sequence": ["factory:package_check"]},
    ]}))
    members.write_text(json.dumps({JSON_T: ["h_pkg"]}))
    rc = main([
        "--decisions", str(decisions), "--network", str(network),
        "--records", str(records), "--members", str(members), "--out", str(out),
    ])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["link"]["auto_linked"] == 1 and summary["link"]["manual_linked"] == 1
    assert load_cluster_map(out) == {"h_pkg": "cluster_00", "h_retry": "cluster_00"}


def test_default_themes_are_stage1_catalog():
    # guard: the linker must use Stage 1's own catalog by default
    res = link_patterns_to_themes(
        [{"pattern_hash": "h", "operation_name": t.keywords[0] + " " + t.keywords[1]}
         for t in DEFAULT_THEMES[:1]]
    )
    assert list(res.auto_linked.values()) == [DEFAULT_THEMES[0].name]
