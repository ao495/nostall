from __future__ import annotations

from no_stall_ai.no_stall.mini_factory import MiniFactory
from no_stall_ai.no_stall.mini_factory.base_template import MiniInstance, MiniTemplate
from no_stall_ai.no_stall.mini_factory import mini_factory as mini_factory_module


class _DummyTemplate(MiniTemplate):
    def __init__(self) -> None:
        super().__init__({})

    def instantiate(self, tuning_params):
        return MiniInstance()


def test_mini_factory_injects_kernel_rules_and_constraints(monkeypatch) -> None:
    factory = MiniFactory(learning_state={})
    monkeypatch.setattr(factory.template_loader, "load", lambda _name: _DummyTemplate())
    monkeypatch.setattr(
        mini_factory_module,
        "_load_kernel_policy_snapshot",
        lambda: {"rules": [{"id": "r1"}], "constraints": {"max_depth": 8}},
    )

    mini = factory.create("dummy-template")

    assert hasattr(mini, "kernel_rules")
    assert hasattr(mini, "kernel_constraints")
    assert mini.kernel_rules == [{"id": "r1"}]
    assert mini.kernel_constraints.get("max_depth") == 8
    assert mini.metadata.get("kernel_rules_count") == 1

