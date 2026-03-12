from __future__ import annotations

from typing import Any

__all__ = [
    "SandboxBreakerConfigV01",
    "SandboxProfileV01",
    "run_parallel_sandbox_breaker_v01",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from .run_parallel_sandbox_v01 import (
            SandboxBreakerConfigV01,
            SandboxProfileV01,
            run_parallel_sandbox_breaker_v01,
        )

        mapping = {
            "SandboxBreakerConfigV01": SandboxBreakerConfigV01,
            "SandboxProfileV01": SandboxProfileV01,
            "run_parallel_sandbox_breaker_v01": run_parallel_sandbox_breaker_v01,
        }
        return mapping[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
