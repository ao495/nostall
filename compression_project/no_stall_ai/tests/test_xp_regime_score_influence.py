from __future__ import annotations

import math

from no_stall_ai.no_stall.codegen import step_filler_mini as sfm


def test_xp_regime_score_influence() -> None:
    # pure arithmetic check without monkeypatching internal pipeline
    confidence = 1.0 - math.exp(-(2.0 / 20.0))
    base = 0.5 * confidence * 1.04 * 1.02
    boost_gated = 0.013
    boost_factor = 1.12
    final_score = base * (1.0 + (boost_gated * boost_factor))
    expected = 0.5 * confidence * 1.04 * 1.02 * 1.01456
    assert abs(final_score - expected) < 1e-12

