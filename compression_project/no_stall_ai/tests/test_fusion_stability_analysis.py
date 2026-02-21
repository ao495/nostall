from __future__ import annotations

from no_stall_ai.no_stall.analysis.structure_weight_analysis import summarize_fusion_stability


def test_fusion_stability_summary_keys() -> None:
    rows = [
        {"fusion_stability_index": 0.70},
        {"fusion_stability_index": 0.75},
        {"fusion_stability_index": 0.80},
        {"fusion_stability_index": 0.85},
    ]
    out = summarize_fusion_stability(rows)
    assert "mean_index" in out
    assert "recent_index" in out
    assert "stability_trend" in out
    assert out["mean_index"] is not None

