from __future__ import annotations

from no_stall_ai.no_stall.loop.structural_evolution_v01 import (
    apply_structural_safety_filter_v01,
    build_structural_evolution_v01,
    extract_structural_signals_v01,
)


def test_extract_structural_signals_basic() -> None:
    history_rows = [
        {"correction": {"triggered": False}},
        {"correction": {"triggered": True}},
        {"correction": {"triggered": False}},
    ]
    explore = {
        "views_count": 6,
        "dropped_views_count": 1,
        "fallback_used": False,
    }
    reinforce = {
        "latest_global_c_index": 0.7,
        "fallback_rate": 0.1,
    }
    trends = {"c_index": "up", "fallback": "flat", "dropped": "flat"}
    variance = {"c_index_var": 0.02, "fallback_var": 0.01, "dropped_var": 0.1}
    meta_policy = {"meta_policy": {"exploration_weight": 0.4, "stability_weight": 0.6}}

    signals = extract_structural_signals_v01(
        history_rows=history_rows,
        explore_summary=explore,
        reinforce_summary=reinforce,
        trends=trends,
        variance=variance,
        meta_policy=meta_policy,
        lookback=8,
    )
    assert 0.0 <= signals["view_utilization"] <= 1.0
    assert 0.0 <= signals["fuse_efficiency"] <= 1.0
    assert 0.0 <= signals["policy_alignment"] <= 1.0


def test_build_structural_evolution_rebuild_path() -> None:
    signals = {
        "view_utilization": 0.5,
        "fuse_efficiency": 0.4,
        "c_index": 0.45,
        "correction_resilience": 0.3,
        "policy_alignment": 0.4,
        "volatility": 0.7,
        "trend_penalty": 0.3,
        "correction_pressure": 0.5,
    }
    structural = build_structural_evolution_v01(signals)
    assert structural["mode"] == "rebuild"
    assert structural["structural_version"] == "v0.1"
    assert "reseed_fuse_paths" in structural["mutation_candidates"]


def test_structural_safety_filter_holds_on_safe_mode() -> None:
    base = {
        "mode": "expand_views",
        "fitness_score": 0.82,
        "selected_mutations": ["enable_new_views"],
        "modifiers": {"enable_new_views": True},
        "structural_version": "v0.1",
    }
    guarded = apply_structural_safety_filter_v01(
        structural=base,
        safe_mode=True,
        fallback_used=False,
    )
    assert guarded["mode"] == "hold"
    assert guarded["safety"]["guarded"] is True
    assert "safe_mode_active" in guarded["safety"]["guard_reason"]

