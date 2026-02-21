from __future__ import annotations

from no_stall_ai import nostall_parallel_runner as runner


class _Mini:
    def __init__(self, role: str) -> None:
        self.role = role
        self.metadata = {"mini_id": f"id-{role}"}


def test_b1_role_quota_balanced_selection() -> None:
    minis = {}
    for i in range(10):
        minis[f"e{i}"] = _Mini("explorer")
    for i in range(10):
        minis[f"s{i}"] = _Mini("stabilizer")
    for i in range(10):
        minis[f"v{i}"] = _Mini("evaluator")

    selected = runner._select_role_balanced_minis(minis, per_mode_target=9)
    roles = [getattr(m, "role", "") for _, m in selected]
    assert len(selected) == 9
    assert roles.count("explorer") >= 3
    assert roles.count("stabilizer") >= 3
    assert roles.count("evaluator") >= 3

