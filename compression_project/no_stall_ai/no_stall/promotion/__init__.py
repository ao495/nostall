"""
Knowledge Promotion Layer (Phase 5).

Bridges Phase 4 theory (Knowledge Promotion Layer = Strength x Stability plane)
to the NoStall Remember layer. Stage 1 of the pipeline is Evidence Convergence
Detection: reading raw experience records and discovering which independent
observations converge onto a shared Pattern.

Pipeline:
    experience_db.jsonl
      -> evidence_convergence_v01  (this package, Stage 1)   <-- start here
      -> pattern_network           (Stage 2, planned)
      -> promotion_decision (A/B/D)(Stage 3-4, planned)
      -> decision_output (GO/WATCH/HOLD)
      -> no_stall.soft_gate.soft_gate_v01 (existing, WARN-only)
"""

from .evidence_convergence_v01 import (
    Evidence,
    ConvergenceResult,
    PatternTheme,
    DEFAULT_THEMES,
    load_evidence,
    detect_convergence,
)
from .pattern_network_v01 import (
    PatternNode,
    PatternEdge,
    PatternCluster,
    PatternNetwork,
    PatternNetworkBuilder,
    build_network_report,
    network_to_dict,
)
from .promotion_decision_v01 import (
    PromotionDecision,
    PromotionDecisionEngine,
    classify_promotion_type,
    build_promotion_report,
    decisions_to_dict,
)
from .soft_gate_adapter_v01 import (
    SoftGateAdapterV01,
    promotion_decision_to_decision_output,
    map_decision,
    build_adapter_report,
)
from .stability_monitor_v01 import (
    PostPromotionOutcome,
    StabilityAssessment,
    StabilityMonitorV01,
    load_outcomes,
    build_stability_report,
)
from .promotion_loop_runner_v01 import (
    LifecycleResult,
    PromotionLoopRunnerV01,
    LIFECYCLE_STATES,
    build_loop_report,
)
from .outcome_collector_v01 import (
    OutcomeCollectorV01,
    load_audit_log,
    build_collector_report,
)

__all__ = [
    # Stage 1: Evidence Convergence Detection
    "Evidence",
    "ConvergenceResult",
    "PatternTheme",
    "DEFAULT_THEMES",
    "load_evidence",
    "detect_convergence",
    # Stage 2: Pattern Network
    "PatternNode",
    "PatternEdge",
    "PatternCluster",
    "PatternNetwork",
    "PatternNetworkBuilder",
    "build_network_report",
    "network_to_dict",
    # Stage 3: Promotion Decision
    "PromotionDecision",
    "PromotionDecisionEngine",
    "classify_promotion_type",
    "build_promotion_report",
    "decisions_to_dict",
    # Stage 4: Soft-Gate Adapter
    "SoftGateAdapterV01",
    "promotion_decision_to_decision_output",
    "map_decision",
    "build_adapter_report",
    # Stage 5: Stability Monitoring
    "PostPromotionOutcome",
    "StabilityAssessment",
    "StabilityMonitorV01",
    "load_outcomes",
    "build_stability_report",
    # Stage 6: Promotion Loop Runner & Lifecycle
    "LifecycleResult",
    "PromotionLoopRunnerV01",
    "LIFECYCLE_STATES",
    "build_loop_report",
    # Stage 7: Real Outcome Collector
    "OutcomeCollectorV01",
    "load_audit_log",
    "build_collector_report",
]
