from __future__ import annotations

from no_stall_ai.no_stall.registries.error_repair_registry import (
    REPAIR_TEMPLATES,
    get_repair_template,
)


def test_error_repair_registry_v01_defines_core_clusters() -> None:
    expected = {
        "missing_pytest",
        "path_error",
        "permission_denied",
        "syntax_error",
        "assertion_error",
    }

    assert expected.issubset(REPAIR_TEMPLATES)
    assert get_repair_template("missing_pytest") is REPAIR_TEMPLATES["missing_pytest"]


def test_missing_pytest_registry_has_priority_strategies() -> None:
    template = REPAIR_TEMPLATES["missing_pytest"]
    strategies = template["strategies"]

    assert strategies[0]["name"] == "direct_install_strategy"
    assert strategies[0]["priority"] == 1
    assert strategies[0]["verify"]["primary"] == ["python", "-m", "pytest", "--version"]
    assert strategies[1]["name"] == "requirements_install_strategy"

