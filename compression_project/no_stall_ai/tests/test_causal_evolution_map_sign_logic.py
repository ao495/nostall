from __future__ import annotations

from no_stall_ai.no_stall.scheduler.build_scheduler_dashboard import _color_for_sign


def test_color_for_sign_logic() -> None:
    assert _color_for_sign(0.2) == "pos"
    assert _color_for_sign(-0.2) == "neg"
    assert _color_for_sign(0.0) == "neutral"
    assert _color_for_sign(0.005, eps=0.01) == "neutral"

