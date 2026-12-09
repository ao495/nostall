"""
Tests for Phase 5.1 Stage 10: history-aware decay cap overlay (downgrade-only).

Policy: if the most recent N Stage 9 events for a cluster all have
decay_factor < threshold (defaults N=2, threshold=0.85), cap the Stage 6
lifecycle_status at WATCHING. Never raise a status; keep the original.

  1. two consecutive low decays cap STABLE_SOFT -> WATCHING
  2. HARD_ELIGIBLE / HARD_APPROVED are capped too
  3. CANDIDATE / WATCHING / DEGRADED are never changed (downgrade-only)
  4. only one low decay -> no cap
  5. low then recovered (latest >= threshold) -> no cap
  6. exactly threshold is NOT below -> no cap
  7. missing / NaN / non-numeric decay in the window -> no cap
  8. other clusters' events are ignored; only the last N are used
  9. original lifecycle_status kept; cap_reason present only when lowered
 10. threshold / consecutive are configurable
 11. config validation
 12. cluster_id override (hand-passed) beats the lifecycle's own
 13. works with real Stage 6 LifecycleResult + Stage 9 store (round-trip)
 14. Stage 10 does not runtime-import frozen Stage 1-7 modules
 15. CLI prints effective_lifecycle_status from a JSONL history
"""

import json

import pytest

from no_stall.promotion.stage10_decay_cap_overlay_v01 import (
    DecayCapConfigV01,
    DecayCapOverlayV01,
    result_to_dict,
    main,
)
from no_stall.promotion.stage9_lifecycle_persistence_v01 import (
    LifecyclePersistenceStoreV01,
    build_event,
)


def _ev(decay, cluster="cluster_00"):
    return {"cluster_id": cluster, "decay_factor": decay}


def _lc(status, cluster="cluster_00", decision="promotion_cluster_00"):
    return {"lifecycle_status": status, "cluster_id": cluster, "decision_id": decision}


overlay = DecayCapOverlayV01()


# 1, 2
@pytest.mark.parametrize("status", ["STABLE_SOFT", "HARD_ELIGIBLE", "HARD_APPROVED"])
def test_two_low_decays_cap_to_watching(status):
    r = overlay.apply(_lc(status), [_ev(0.80), _ev(0.70)])
    assert r.effective_lifecycle_status == "WATCHING"
    assert r.lifecycle_status == status
    assert r.cap_applied is True
    assert r.low_decay_streak is True
    assert "0.85" in r.cap_reason and status in r.cap_reason


# 3
@pytest.mark.parametrize("status", ["CANDIDATE", "WATCHING", "DEGRADED", "SOMETHING_NEW"])
def test_never_raises_or_changes_low_statuses(status):
    r = overlay.apply(_lc(status), [_ev(0.10), _ev(0.10)])
    assert r.effective_lifecycle_status == status
    assert r.cap_applied is False
    assert r.cap_reason is None
    assert r.low_decay_streak is True  # condition met, but nothing to lower


# 4, 5, 6
@pytest.mark.parametrize("history", [
    [_ev(0.80)],                       # only one event
    [_ev(0.90), _ev(0.80)],            # only latest is low
    [_ev(0.80), _ev(0.90)],            # recovered
    [_ev(0.80), _ev(0.85)],            # exactly threshold is not below
    [],
])
def test_no_cap_without_full_streak(history):
    r = overlay.apply(_lc("STABLE_SOFT"), history)
    assert r.effective_lifecycle_status == "STABLE_SOFT"
    assert r.cap_applied is False
    assert r.cap_reason is None


# 7
@pytest.mark.parametrize("bad", [None, float("nan"), "0.5", True])
def test_missing_or_invalid_decay_breaks_streak(bad):
    r = overlay.apply(_lc("STABLE_SOFT"), [_ev(0.70), _ev(bad)])
    assert r.effective_lifecycle_status == "STABLE_SOFT"
    assert r.recent_decay_factors[-1] is None


# 8
def test_filters_cluster_and_uses_last_n():
    history = [
        _ev(0.50), _ev(0.50),              # old low streak, superseded
        _ev(0.95),
        _ev(0.10, cluster="cluster_01"),   # other cluster: ignored
        _ev(0.80),
        _ev(0.10, cluster="cluster_01"),
        _ev(0.82),
    ]
    r = overlay.apply(_lc("STABLE_SOFT"), history)
    assert r.recent_decay_factors == (0.80, 0.82)
    assert r.effective_lifecycle_status == "WATCHING"

    r2 = overlay.apply(_lc("STABLE_SOFT"), history[:5])
    assert r2.recent_decay_factors == (0.95, 0.80)
    assert r2.effective_lifecycle_status == "STABLE_SOFT"


# 9
def test_result_dict_keeps_original_and_new_fields():
    d = result_to_dict(overlay.apply(_lc("HARD_ELIGIBLE"), [_ev(0.6), _ev(0.6)]))
    assert d["lifecycle_status"] == "HARD_ELIGIBLE"
    assert d["effective_lifecycle_status"] == "WATCHING"
    assert d["cap_reason"]
    assert d["recent_decay_factors"] == [0.6, 0.6]
    json.dumps(d)  # serializable


# 10
def test_threshold_and_consecutive_configurable():
    hist = [_ev(0.80), _ev(0.80)]
    strict = DecayCapOverlayV01(DecayCapConfigV01(decay_threshold=0.75))
    assert strict.apply(_lc("STABLE_SOFT"), hist).effective_lifecycle_status == "STABLE_SOFT"

    three = DecayCapOverlayV01(DecayCapConfigV01(consecutive_required=3))
    assert three.apply(_lc("STABLE_SOFT"), hist).effective_lifecycle_status == "STABLE_SOFT"
    r = three.apply(_lc("STABLE_SOFT"), [_ev(0.8)] + hist)
    assert r.effective_lifecycle_status == "WATCHING"
    assert r.consecutive_required == 3

    one = DecayCapOverlayV01(DecayCapConfigV01(consecutive_required=1))
    assert one.apply(_lc("STABLE_SOFT"), [_ev(0.8)]).effective_lifecycle_status == "WATCHING"


# 11
@pytest.mark.parametrize("kwargs", [
    {"decay_threshold": -0.1}, {"decay_threshold": 1.5},
    {"decay_threshold": float("nan")}, {"decay_threshold": "0.85"},
    {"consecutive_required": 0}, {"consecutive_required": 1.5},
    {"consecutive_required": True},
])
def test_config_validation(kwargs):
    with pytest.raises(ValueError):
        DecayCapConfigV01(**kwargs)


# 12
def test_cluster_id_override_and_plain_status_string():
    hist = [_ev(0.7, "cluster_07"), _ev(0.7, "cluster_07")]
    r = overlay.apply("STABLE_SOFT", hist, cluster_id="cluster_07")
    assert r.cluster_id == "cluster_07"
    assert r.effective_lifecycle_status == "WATCHING"

    # lifecycle says cluster_00, override points elsewhere -> override wins
    r2 = overlay.apply(_lc("STABLE_SOFT"), hist, cluster_id="cluster_07")
    assert r2.effective_lifecycle_status == "WATCHING"
    assert overlay.apply(_lc("STABLE_SOFT"), hist).effective_lifecycle_status == "STABLE_SOFT"


# 13
class _Eval:
    stability_status = "STABLE"
    self_destruction_risk = 0.1


class _RunResult:
    def __init__(self, decay):
        self.cluster_id = "cluster_00"
        self.decision_id = "promotion_cluster_00"
        self.governance_unlocked = True
        self.evaluation = _Eval()
        self.decay_factor = decay
        self.original_outcomes = ()
        self.enriched_outcomes = ()
        self.injected_tokens = ()


def test_with_real_stage6_result_and_stage9_store(tmp_path):
    from no_stall.promotion.promotion_loop_runner_v01 import LifecycleResult

    lc = LifecycleResult(
        decision_id="promotion_cluster_00", cluster_id="cluster_00",
        promotion_type="SOFT", lifecycle_status="STABLE_SOFT",
        initial_governance=0.7, projected_governance=0.85,
        final_score_initial=0.78, final_score_reevaluated=0.805,
        governance_unlocked=True, hard_eligible=False, hard_approved=False,
        stability_status="STABLE",
    )
    store = LifecyclePersistenceStoreV01(tmp_path / "h.jsonl")
    store.append(build_event(_RunResult(0.83), run_id="r1"))
    r = overlay.apply_from_store(lc, store)
    assert r.effective_lifecycle_status == "STABLE_SOFT"  # only 1 event yet

    store.append(build_event(_RunResult(0.79), run_id="r2"))
    r = overlay.apply_from_store(lc, store)
    assert r.effective_lifecycle_status == "WATCHING"
    assert r.decision_id == "promotion_cluster_00"
    assert lc.lifecycle_status == "STABLE_SOFT"  # Stage 6 result untouched
    assert len(store.load_all()) == 2            # Stage 9 history untouched


# 14
def test_no_runtime_import_of_frozen_core():
    import ast
    import no_stall.promotion.stage10_decay_cap_overlay_v01 as mod

    tree = ast.parse(open(mod.__file__, encoding="utf-8").read())
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.append(node.module or "")
    frozen = (
        "evidence_convergence_v01", "pattern_network_v01", "promotion_decision_v01",
        "soft_gate_adapter_v01", "stability_monitor_v01", "promotion_loop_runner_v01",
        "outcome_collector_v01", "stage78_composable_runner_v01",
        "trust_signal_integration_v01",
    )
    for n in names:
        assert not any(f in n for f in frozen), f"unexpected import {n}"


# 15
def test_cli(tmp_path, capsys):
    path = tmp_path / "h.jsonl"
    path.write_text(
        "\n".join(json.dumps(_ev(d)) for d in (0.8, 0.7)) + "\n", encoding="utf-8"
    )
    assert main([
        "--lifecycle-status", "HARD_ELIGIBLE", "--cluster-id", "cluster_00",
        "--history", str(path),
    ]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["effective_lifecycle_status"] == "WATCHING"
    assert out["lifecycle_status"] == "HARD_ELIGIBLE"

    assert main([
        "--lifecycle-status", "HARD_ELIGIBLE", "--cluster-id", "cluster_00",
        "--history", str(path), "--threshold", "0.6",
    ]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["effective_lifecycle_status"] == "HARD_ELIGIBLE"
    assert out["cap_reason"] is None
