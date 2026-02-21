from __future__ import annotations

import json
from pathlib import Path

from no_stall_ai.no_stall.reasoning.build_parallel_civilization_gene_v23 import (
    build_parallel_civilization_gene_v23,
)


def test_build_parallel_civilization_gene_v23_outputs_signature(tmp_path: Path) -> None:
    multi = tmp_path / "convergence_parallel_multi_compare_v22.json"
    out = tmp_path / "convergence_parallel_civilization_gene_v23.json"
    multi.write_text(
        json.dumps(
            {
                "version": "v2.2",
                "profiles": [
                    {
                        "profile": "baseline",
                        "selected_branch_id": "B001",
                        "winner_contributions": {
                            "policy_net": 0.01,
                            "evolution_net": 0.02,
                            "civilization_trend_net": 0.01,
                            "driver_affinity_net": 0.00,
                        },
                        "selected_traits": {"name": "balanced", "conservative": False},
                    },
                    {
                        "profile": "regulation_heavy",
                        "selected_branch_id": "B003",
                        "winner_contributions": {
                            "policy_net": 0.03,
                            "evolution_net": 0.01,
                            "civilization_trend_net": 0.02,
                            "driver_affinity_net": 0.01,
                        },
                        "selected_traits": {
                            "name": "conservative",
                            "conservative": True,
                            "depth_heavy": False,
                            "reset_heavy": True,
                        },
                    },
                ],
                "winner": {
                    "profile": "regulation_heavy",
                    "selected_branch_id": "B003",
                    "winner_contributions": {
                        "policy_net": 0.03,
                        "evolution_net": 0.01,
                        "civilization_trend_net": 0.02,
                        "driver_affinity_net": 0.01,
                    },
                    "selected_traits": {
                        "name": "conservative",
                        "conservative": True,
                        "depth_heavy": False,
                        "reset_heavy": True,
                    },
                },
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    result = build_parallel_civilization_gene_v23(
        multi_compare_json=multi,
        output_json=out,
        top_n=3,
    )

    assert result == out
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload.get("version") == "v2.3"
    assert payload.get("winner_profile") == "regulation_heavy"
    top = payload.get("gene_signature_top", [])
    assert isinstance(top, list)
    assert len(top) == 3
    dominant = payload.get("dominant_gene", {})
    assert isinstance(dominant, dict)
    assert str(dominant.get("gene", "")) in {"policy", "evolution", "civilization_trend", "driver_affinity"}
    summary = payload.get("contribution_summary", {})
    assert 0.0 <= float(summary.get("stability_index", 0.0)) <= 1.0
    traits = payload.get("trait_signature", [])
    assert isinstance(traits, list)
    assert "conservative" in traits

