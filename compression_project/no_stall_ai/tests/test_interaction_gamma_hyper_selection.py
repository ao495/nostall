from __future__ import annotations

from pathlib import Path

from no_stall_ai.no_stall.codegen.interaction_gamma_hyper_meta import (
    resolve_interaction_gamma_hyper_params,
    update_interaction_gamma_hyper_meta,
)


def test_interaction_gamma_hyper_params_change_by_feedback(tmp_path: Path) -> None:
    path = tmp_path / "interaction_gamma_hyper_xp.json"
    for _ in range(6):
        update_interaction_gamma_hyper_meta(
            mode="research_opt",
            cause="sigma_drop",
            reward_alpha=0.8,
            reward_decay=-0.2,
            path=path,
        )
    for _ in range(6):
        update_interaction_gamma_hyper_meta(
            mode="robust_opt",
            cause="law_reject",
            reward_alpha=-0.8,
            reward_decay=0.8,
            path=path,
        )
    a1, d1, _, _ = resolve_interaction_gamma_hyper_params(
        mode="research_opt",
        cause="sigma_drop",
        path=path,
    )
    a2, d2, _, _ = resolve_interaction_gamma_hyper_params(
        mode="robust_opt",
        cause="law_reject",
        path=path,
    )
    assert a1 != a2
    assert d1 != d2
