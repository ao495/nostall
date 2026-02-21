from __future__ import annotations

import pytest

from no_stall_ai.no_stall.codegen.fusion_stability_gate import apply_stability_gate


def test_apply_stability_gate_bounds() -> None:
    assert apply_stability_gate(0.4, 1.0) == pytest.approx(0.4)
    assert apply_stability_gate(0.4, 0.0) == pytest.approx(0.2)
    assert apply_stability_gate(0.4, 0.5) == pytest.approx(0.3)
