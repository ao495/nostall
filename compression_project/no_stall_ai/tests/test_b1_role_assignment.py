from __future__ import annotations

from no_stall_ai.no_stall.mini_factory import MiniFactory
from no_stall_ai.no_stall.mini_factory.base_template import MiniInstance, MiniTemplate
from no_stall_ai.no_stall.mini_factory import mini_factory as mini_factory_module


class _DummyTemplate(MiniTemplate):
    def __init__(self) -> None:
        super().__init__({})

    def instantiate(self, tuning_params):
        return MiniInstance()


def test_b1_role_assignment_balanced_cycle(monkeypatch) -> None:
    factory = MiniFactory(learning_state={})
    monkeypatch.setattr(factory.template_loader, "load", lambda _name: _DummyTemplate())
    monkeypatch.setattr(
        mini_factory_module,
        "_load_kernel_policy_snapshot",
        lambda: {"rules": [], "constraints": {}},
    )

    minis = [factory.create("dummy-template") for _ in range(6)]
    roles = [str(getattr(m, "role", "")) for m in minis]
    assert set(roles) == {"explorer", "stabilizer", "evaluator"}
    assert roles.count("explorer") == 2
    assert roles.count("stabilizer") == 2
    assert roles.count("evaluator") == 2

