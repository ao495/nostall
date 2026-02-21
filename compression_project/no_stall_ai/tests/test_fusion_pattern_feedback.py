from __future__ import annotations

import pytest

from no_stall_ai.no_stall.codegen.multi_pattern_stability_engine import compute_pattern_prior


def test_compute_pattern_prior_bounds() -> None:
    assert compute_pattern_prior([]) == pytest.approx(0.0)
    prior = compute_pattern_prior(
        [
            {
                "pattern_id": "p1",
                "stability_score": 0.8,
                "transition_support": 0.7,
            }
        ]
    )
    assert prior > 0.0
    assert prior <= 0.5

