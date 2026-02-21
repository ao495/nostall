"""ExecutionMini v2 - 外部推論拡張レイヤー（Extended Reasoning Layer）"""

from .exec_core import run_external_reasoning, get_execution_history
from .verifier_bridge import verify_output, verify_with_guard_qa
from .service import app

__all__ = [
    "run_external_reasoning",
    "get_execution_history",
    "verify_output",
    "verify_with_guard_qa",
    "app"
]

