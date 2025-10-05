"""Compression mode implementations."""
from .standard import run_standard
from .extreme import run_extreme
from .hybrid import run_hybrid
from .hybrid_v2 import run_hybrid_v2
from .auto import run_auto

__all__ = ["run_standard", "run_extreme", "run_hybrid", "run_hybrid_v2", "run_auto"]
