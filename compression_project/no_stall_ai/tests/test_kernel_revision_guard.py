from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.map_kernel.law_revision_guard import build_revision_decision


def _write(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_kernel_revision_guard_rejects_on_threshold(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    stats_path = tmp_path / "stats.json"
    cand_path = tmp_path / "cand.json"
    out_path = tmp_path / "decision.json"

    _write(
        state_path,
        {
            "laws": {"drift_correction_law": {"weight": 1.0}},
            "constraints": {"forbidden_modes": []},
            "explore_stabilize_ratio": {"explore": 0.5, "stabilize": 0.5},
        },
    )
    _write(
        stats_path,
        {
            "match_rate": 0.60,
            "divergence_patterns": {"stabilize→converge": 5},
            "zero_api_summary": {"avg_confidence": 0.80},
        },
    )
    _write(cand_path, {"law_adjustments": {"drift_correction_law": 0.03}})

    payload = build_revision_decision(
        kernel_state_path=state_path,
        stats_path=stats_path,
        candidates_path=cand_path,
        output_path=out_path,
    )
    assert payload["decision"] == "reject"
    assert payload["stage"] == "threshold_gate"
    assert out_path.exists()


def test_kernel_revision_guard_approves_when_all_checks_pass(tmp_path: Path) -> None:
    state_path = tmp_path / "state.json"
    stats_path = tmp_path / "stats.json"
    cand_path = tmp_path / "cand.json"
    out_path = tmp_path / "decision.json"

    _write(
        state_path,
        {
            "laws": {
                "drift_correction_law": {"weight": 1.0},
                "consistency_law": {"weight": 1.0},
                "mode_selection_law": {"weight": 1.0},
                "future_attractor_law": {"weight": 1.0},
                "cost_efficiency_law": {"weight": 1.0},
            },
            "constraints": {"forbidden_modes": []},
            "explore_stabilize_ratio": {"explore": 0.5, "stabilize": 0.5},
        },
    )
    _write(
        stats_path,
        {
            "match_rate": 0.82,
            "divergence_patterns": {"stabilize→converge": 6},
            "zero_api_summary": {"avg_confidence": 0.72},
        },
    )
    _write(
        cand_path,
        {
            "law_adjustments": {
                "drift_correction_law": 0.04,
                "consistency_law": -0.01,
                "mode_selection_law": 0.02,
            }
        },
    )

    payload = build_revision_decision(
        kernel_state_path=state_path,
        stats_path=stats_path,
        candidates_path=cand_path,
        output_path=out_path,
    )
    assert payload["decision"] == "approve"
    assert payload["stage"] == "final_approval"
    assert "dry_run" in payload

