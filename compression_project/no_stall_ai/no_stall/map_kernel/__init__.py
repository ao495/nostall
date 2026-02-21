from __future__ import annotations

"""
Map Kernel public API.

Import cost and module re-load warnings are reduced by deferring heavy imports
until each public function is actually called.
"""

__all__ = [
    "run_kernel_cycle",
    "get_latest_recommendation",
    "get_latest_kernel_bias",
    "run_law_discovery_cycle",
    "apply_kernel_revision",
    "build_revision_candidates",
    "build_revision_decision",
    "build_mini_role_impact_data",
    "build_mini_role_impact_dashboard",
    "build_role_weight_adjustments",
    "run_zero_api_core",
]


def run_kernel_cycle(*args, **kwargs):
    from .map_kernel_recommender import run_kernel_cycle as _impl

    return _impl(*args, **kwargs)


def get_latest_recommendation(*args, **kwargs):
    from .map_kernel_recommender import get_latest_recommendation as _impl

    return _impl(*args, **kwargs)


def get_latest_kernel_bias(*args, **kwargs):
    from .map_kernel_recommender import get_latest_kernel_bias as _impl

    return _impl(*args, **kwargs)


def run_law_discovery_cycle(*args, **kwargs):
    from .law_discovery_engine import run_law_discovery_cycle as _impl

    return _impl(*args, **kwargs)


def apply_kernel_revision(*args, **kwargs):
    from .law_revision_applier import apply_kernel_revision as _impl

    return _impl(*args, **kwargs)


def build_revision_candidates(*args, **kwargs):
    from .law_revision_engine import build_revision_candidates as _impl

    return _impl(*args, **kwargs)


def build_revision_decision(*args, **kwargs):
    from .law_revision_guard import build_revision_decision as _impl

    return _impl(*args, **kwargs)


def build_mini_role_impact_data(*args, **kwargs):
    from .mini_role_impact_engine import build_mini_role_impact_data as _impl

    return _impl(*args, **kwargs)


def build_mini_role_impact_dashboard(*args, **kwargs):
    from .build_mini_role_impact_dashboard import build_mini_role_impact_dashboard as _impl

    return _impl(*args, **kwargs)


def build_role_weight_adjustments(*args, **kwargs):
    from .role_weight_revision_engine import build_role_weight_adjustments as _impl

    return _impl(*args, **kwargs)


def run_zero_api_core(*args, **kwargs):
    from .zero_api_core import run_zero_api_core as _impl

    return _impl(*args, **kwargs)
