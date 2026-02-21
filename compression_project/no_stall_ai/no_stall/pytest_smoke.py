"""Pytest plugin supplying the --smoke flag."""

def pytest_addoption(parser):
    parser.addoption(
        "--smoke",
        action="store_true",
        default=False,
        help="Run only smoke tests (alias for -m smoke).",
    )


def pytest_configure(config):
    if config.getoption("--smoke"):
        config.option.markexpr = "smoke"


__all__ = ["pytest_addoption", "pytest_configure"]
