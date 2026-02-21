"""Public exports for the no_stall package."""

from .version import __version__  # noqa: F401

from .context import (
    EvaluationRecord,
    EvaluationState,
    ContextMonitor,
    as_dict,
)
from .detectors import LoopDetector
from .metrics import entropy_like, length_delta, lexical_diversity, self_similarity
from .policy import SwitchPolicy
from .prompts import PROMPTS
from .router import NoStallRouter
from .scorer import StateScorer
from .notify import notify

# Keep top-level compatibility for legacy imports (tests/tools), while still
# allowing environments without optional crypto dependencies to import package.
try:  # pragma: no cover - optional dependency path
    from .logger import StateLogger  # type: ignore
except Exception:  # pragma: no cover
    StateLogger = None  # type: ignore

__all__ = [
    "__version__",
    "EvaluationRecord",
    "EvaluationState",
    "ContextMonitor",
    "LoopDetector",
    "StateScorer",
    "SwitchPolicy",
    "NoStallRouter",
    "PROMPTS",
    "notify",
    "lexical_diversity",
    "self_similarity",
    "length_delta",
    "entropy_like",
    "as_dict",
]

if StateLogger is not None:
    __all__.append("StateLogger")
