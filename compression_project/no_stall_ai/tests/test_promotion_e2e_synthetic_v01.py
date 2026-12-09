"""E2E smoke on synthetic data: theme link -> cluster map -> adapter -> Stage 7-10.

The fixture is regenerated into tmp_path from the generator (so the committed
data/synthetic/promotion_e2e_v01/ copy and the generator cannot drift apart
silently), then the whole pipeline runs and the scenario is asserted.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.generate_promotion_e2e_synthetic_v01 import DEFAULT_OUT_DIR, generate
from scripts.run_promotion_e2e_synthetic_v01 import run_pipeline

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    base = tmp_path_factory.mktemp("e2e")
    generate(base / "data")
    return run_pipeline(base / "data", base / "out"), base


def test_committed_fixture_matches_generator(tmp_path):
    generate(tmp_path)
    committed = ROOT / DEFAULT_OUT_DIR
    for f in sorted(tmp_path.iterdir()):
        assert (committed / f.name).read_text(encoding="utf-8") == f.read_text(
            encoding="utf-8"
        ), f.name


def test_stage1_3_promote_only_pipeline_cluster(report):
    r, _ = report
    types = {d["cluster_id"]: d["promotion_type"] for d in r["decisions"]}
    assert types["cluster_00"] == "SOFT"
    assert types["cluster_01"] not in ("HARD", "SOFT")
    assert r["network_clusters"]["cluster_01"] == ["Encoding_Robustness"]


def test_theme_link_and_cluster_map(report):
    r, _ = report
    assert r["theme_link"]["auto_linked"]["syn_h_retry_backoff"] == "Retry_Backoff_Strategy"
    assert list(r["theme_link"]["ambiguous"]) == ["syn_h_ambiguous"]
    assert r["theme_link"]["unmatched"] == ["syn_h_unmatched"]
    # only patterns of the promoted cluster are mapped; operation_name
    # "code_fix" spans both clusters, yet syn_h_encoding is NOT pulled in
    assert r["cluster_map"] == {
        "syn_h_config_repair": "cluster_00",
        "syn_h_json_fallback": "cluster_00",
        "syn_h_json_validate": "cluster_00",
        "syn_h_retry_backoff": "cluster_00",
    }


def test_runs_walk_through_stage7_to_stage10(report):
    r, _ = report
    rows = [run["clusters"][0] for run in r["runs"]]
    assert [c["decay_factor"] for c in rows] == [0.95, 0.82, 0.80, 0.78]
    assert all(c["outcomes"] == 12 for c in rows)            # Stage 7 collected
    assert [c["stage6_lifecycle"] for c in rows] == [
        "HARD_ELIGIBLE", "HARD_ELIGIBLE", "HARD_ELIGIBLE", "DEGRADED",
    ]
    assert [c["stage10_effective"] for c in rows] == [
        "HARD_ELIGIBLE", "HARD_ELIGIBLE", "WATCHING", "DEGRADED",
    ]
    assert rows[2]["stage10_cap_applied"] is True
    assert rows[3]["injected_signals"]                        # Stage 8 overlay
    assert rows[3]["governance_unlocked"] is False


def test_unknown_patterns_are_warned_in_stage9(report):
    r, base = report
    for run in r["runs"]:
        assert run["unknown_patterns"] == [
            "syn_h_ambiguous", "syn_h_encoding", "syn_h_unmatched",
        ]
    assert r["stage9_events"] == 4
    warned = {w.split(":")[0] for w in r["stage9_warnings_last_event"]}
    assert warned == {"syn_h_ambiguous", "syn_h_encoding", "syn_h_unmatched"}
    lines = (base / "out" / "lifecycle_history_v01.jsonl").read_text().splitlines()
    assert len(lines) == 4 and all(json.loads(x)["warnings"] for x in lines)


def test_rerun_is_deterministic(report):
    r, base = report
    again = run_pipeline(base / "data", base / "out")
    assert again == r
