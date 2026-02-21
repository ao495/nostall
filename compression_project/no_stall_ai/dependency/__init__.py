"""Dependency helpers for Mini Civilization Gen-1 analysis."""

from .dependency_graph import build_dependency_graph, break_cycle, detect_cycle

__all__ = ["build_dependency_graph", "detect_cycle", "break_cycle"]
