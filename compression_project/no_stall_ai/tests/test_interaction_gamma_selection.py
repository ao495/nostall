from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_xp import (
    resolve_interaction_gamma,
    update_interaction_gamma_xp,
)


def test_interaction_gamma_changes_by_mode_and_cause(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_xp.json"
    # boost research/sigma pair
    for _ in range(8):
        update_interaction_gamma_xp(mode="research_opt", cause="sigma_drop", reward=1.0, path=path)
    # suppress robust/law pair
    for _ in range(8):
        update_interaction_gamma_xp(mode="robust_opt", cause="law_reject", reward=-1.0, path=path)

    gm1, gc1, gf1 = resolve_interaction_gamma(mode="research_opt", cause="sigma_drop", path=path)
    gm2, gc2, gf2 = resolve_interaction_gamma(mode="robust_opt", cause="law_reject", path=path)
    assert gf1 > gf2
    assert gm1 >= gm2
    assert gc1 >= gc2
