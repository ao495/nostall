from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.build_kernel_revision_dashboard import build_kernel_revision_dashboard


def test_kernel_revision_dashboard_render(tmp_path: Path) -> None:
    cand = tmp_path / "kernel_revision_candidates.json"
    stats = tmp_path / "zero_api_daily_stats.json"
    decision = tmp_path / "kernel_revision_decision.json"
    out = tmp_path / "kernel_revision_dashboard.html"

    cand.write_text(
        json.dumps(
            {
                "date": "2026-02-18",
                "law_adjustments": {"drift_correction_law": 0.04, "consistency_law": -0.01},
                "role_adjustments": {"drift_correction_law": 0.02},
                "fused_adjustments": {"drift_correction_law": 0.05, "consistency_law": -0.01},
                "fusion_metadata": {"alpha": 0.5, "clamp": 0.2},
                "rule_adjustments": [
                    {"rule_id": "r_stabilize", "suggested_change": "reduce_weight", "confidence": 0.71}
                ],
                "divergence_signals": {
                    "top_kernel_misfires": ["stabilize→converge"],
                    "top_zero_api_misfires": ["converge→stabilize"],
                    "zero_api_overrides": 10,
                    "kernel_hard_correct": 6,
                },
                "context": {"total": 20, "match_rate": 0.7},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    stats.write_text(json.dumps({"total": 20, "match_rate": 0.7}, ensure_ascii=False), encoding="utf-8")
    decision.write_text(
        json.dumps({"decision": "approve", "reason": "all_checks_passed", "stage": "final_approval"}, ensure_ascii=False),
        encoding="utf-8",
    )

    p = build_kernel_revision_dashboard(candidates_json=cand, stats_json=stats, decision_json=decision, output_html=out)
    assert p.exists()
    html = p.read_text(encoding="utf-8")
    assert "Kernel Auto-Revision Dashboard" in html
    assert "drift_correction_law" in html
    assert "r_stabilize" in html
    assert "Guard Decision" in html
    assert "approve" in html
    assert "Fused Adjustments" in html
