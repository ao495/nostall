#!/usr/bin/env python3
"""
run_loopheal_v01.py - LoopHeal PDCA Automation System
Consumes WatchDog alerts and automatically tunes parameters for improvement
"""

import json
import sys
import logging
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime, timezone
from enum import Enum
from dataclasses import dataclass, asdict


# ============================================================================
# Logging Setup
# ============================================================================

def setup_escalation_logger(log_dir: str = "reports/nostall_os/loopheal") -> logging.Logger:
    """Setup logger for ESCALATE events"""
    log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("loopheal_escalation")
    logger.setLevel(logging.WARNING)

    if not logger.handlers:
        handler = logging.FileHandler(
            log_path / "escalations.log",
            encoding="utf-8"
        )
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%SZ"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger


# ============================================================================
# Constants & Enums
# ============================================================================

class AlertType(Enum):
    LOW_SUCCESS_RATE = "low_success_rate"
    HIGH_LATENCY = "high_latency"
    NEW_ERROR_CATEGORY = "new_error_category"
    CONSECUTIVE_FAILURES = "consecutive_failures"


class Strategy(Enum):
    INCREASE_TIMEOUT = "increase_timeout"
    INCREASE_RETRY = "increase_retry"
    DECREASE_BATCH_SIZE = "decrease_batch_size"
    RESET_PARAMETERS = "reset_parameters"
    FALLBACK_EXECUTION = "fallback_execution"
    ESCALATE_HUMAN = "escalate_human"


class Decision(Enum):
    KEEP_NEW_PARAMS = "keep_new_params"
    ACCEPT_WITH_CAUTION = "accept_with_caution"
    TRY_NEXT_STRATEGY = "try_next_strategy"
    ESCALATE = "escalate"


# Default parameters
DEFAULT_PARAMS = {
    "timeout_sec": 30,
    "max_retries": 3,
    "batch_size": 4,
}

PARAM_LIMITS = {
    "timeout_sec": {"min": 15, "max": 120},
    "max_retries": {"min": 0, "max": 10},
    "batch_size": {"min": 1, "max": 8},
}


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class Alert:
    alert_type: str
    severity: str
    message: str
    threshold: Any
    observed_value: Any
    run_id: str = ""
    metric_index: int = -1
    operation: str = "unknown"
    timestamp: str = ""


@dataclass
class ParameterProposal:
    strategy: Strategy
    new_params: Dict[str, Any]
    justification: str
    expected_benefit: str


@dataclass
class ExecutionResult:
    success: bool
    latency_ms: float
    error_category: Optional[str]
    run_id: str


@dataclass
class ImprovementMetrics:
    success_rate_improved: bool
    latency_improved: bool
    no_regression: bool
    overall_improved: bool


@dataclass
class LoopHealAction:
    alert: Alert
    strategy: Strategy
    new_params: Dict[str, Any]
    decision: Decision
    metrics: ImprovementMetrics
    timestamp: str


# ============================================================================
# 1. Alert 解析 (Parse Alerts from WatchDog Report)
# ============================================================================

def load_watchdog_report(report_file: str = "reports/nostall_os/watchdog/watchdog_report.json") -> Tuple[List[Alert], List[Dict]]:
    """Load alerts from WatchDog report"""
    alerts = []
    raw_alerts = []

    path = Path(report_file)
    if not path.exists():
        return alerts, raw_alerts

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            report = json.load(f)
            raw_alerts = report.get("alerts", [])

            for raw_alert in raw_alerts:
                alert = Alert(
                    alert_type=raw_alert.get("alert_type", "unknown"),
                    severity=raw_alert.get("severity", "INFO"),
                    message=raw_alert.get("message", ""),
                    threshold=raw_alert.get("threshold"),
                    observed_value=raw_alert.get("observed_value"),
                    run_id=raw_alert.get("run_id", ""),
                    metric_index=raw_alert.get("metric_index", -1),
                    operation=raw_alert.get("operation", "unknown"),
                    timestamp=raw_alert.get("timestamp", ""),
                )
                alerts.append(alert)
    except Exception as e:
        print(f"[LoopHeal] Error loading watchdog report: {e}")

    return alerts, raw_alerts


def classify_alert_priority(alerts: List[Alert]) -> List[Alert]:
    """Sort alerts by priority (CRITICAL > WARNING > INFO)"""
    severity_order = {"CRITICAL": 0, "WARNING": 1, "INFO": 2}
    return sorted(alerts, key=lambda a: severity_order.get(a.severity, 3))


# ============================================================================
# 2. 戦略選択 (Select Strategy Based on Alert Type)
# ============================================================================

def select_strategy(
    alert: Alert,
    metrics_history: List[Dict],
    current_params: Optional[Dict[str, Any]] = None
) -> Tuple[Strategy, Optional[str]]:
    """
    Alert type + Operation → Select tuning strategy
    Operation-specific tuning: code_fix + latency/timeout → INCREASE_TIMEOUT (priority)
    Returns: (strategy, escalation_reason if applicable)
    """
    alert_type = alert.alert_type
    operation = alert.operation

    # Check if parameters are already at limits
    if current_params:
        is_at_limit, limit_reason = check_parameter_limits(current_params)
        if is_at_limit:
            # Already tuned to max, cannot improve further
            return Strategy.ESCALATE_HUMAN, f"Parameters at limits: {limit_reason}"

    # Operation-specific tuning: code_fix with high latency
    if operation == "code_fix" and alert_type == AlertType.HIGH_LATENCY.value:
        # code_fix operations often hit timeout at ~12-13s latency
        # Priority action: increase timeout to recover http_exception failures
        return Strategy.INCREASE_TIMEOUT, None

    if alert_type == AlertType.LOW_SUCCESS_RATE.value:
        # Priority: Timeout → Retry → Escalate
        # Check if previous runs had high latency
        if len(metrics_history) >= 2:
            recent_latency = metrics_history[-1].get("latency_ms") or \
                            metrics_history[-1].get("avg_latency_ms", 0)
            previous_latency = metrics_history[-2].get("latency_ms") or \
                              metrics_history[-2].get("avg_latency_ms", 0)

            if recent_latency and previous_latency:
                if recent_latency < 10000:  # Not timeout-related
                    return Strategy.INCREASE_RETRY, None

        return Strategy.INCREASE_TIMEOUT, None

    elif alert_type == AlertType.HIGH_LATENCY.value:
        # Priority: Timeout → Reduce batch → Monitor
        return Strategy.INCREASE_TIMEOUT, None

    elif alert_type == AlertType.NEW_ERROR_CATEGORY.value:
        # Depend on error type
        error_cat = alert.observed_value
        if error_cat == "runtime_error":
            return Strategy.INCREASE_TIMEOUT, None
        elif error_cat == "tool_error":
            return Strategy.INCREASE_RETRY, None
        else:  # integration_error, unknown_error
            return Strategy.ESCALATE_HUMAN, f"Unhandled error category: {error_cat}"

    elif alert_type == AlertType.CONSECUTIVE_FAILURES.value:
        # Try fallback, then reset, then escalate
        return Strategy.RESET_PARAMETERS, None

    return Strategy.ESCALATE_HUMAN, "Unknown alert type"


def get_next_strategy(current_strategy: Strategy) -> Optional[Strategy]:
    """Get the next strategy to try if current one fails"""
    strategy_fallback = {
        Strategy.INCREASE_TIMEOUT: Strategy.INCREASE_RETRY,
        Strategy.INCREASE_RETRY: Strategy.ESCALATE_HUMAN,
        Strategy.DECREASE_BATCH_SIZE: Strategy.ESCALATE_HUMAN,
        Strategy.RESET_PARAMETERS: Strategy.FALLBACK_EXECUTION,
        Strategy.FALLBACK_EXECUTION: Strategy.ESCALATE_HUMAN,
        Strategy.ESCALATE_HUMAN: None,
    }
    return strategy_fallback.get(current_strategy)


# ============================================================================
# 3. パラメータ提案 (Propose Parameters for Strategy)
# ============================================================================

def propose_parameters(strategy: Strategy, current_params: Dict[str, Any]) -> ParameterProposal:
    """
    戦略 → パラメータ変更を提案
    Returns new parameters and justification
    """
    new_params = current_params.copy()

    if strategy == Strategy.INCREASE_TIMEOUT:
        new_params["timeout_sec"] = min(
            current_params["timeout_sec"] + 10,
            PARAM_LIMITS["timeout_sec"]["max"]
        )
        return ParameterProposal(
            strategy=strategy,
            new_params=new_params,
            justification="Increase timeout to allow slower executions to complete",
            expected_benefit="Reduce timeout-related failures"
        )

    elif strategy == Strategy.INCREASE_RETRY:
        new_params["max_retries"] = min(
            current_params["max_retries"] + 1,
            PARAM_LIMITS["max_retries"]["max"]
        )
        return ParameterProposal(
            strategy=strategy,
            new_params=new_params,
            justification="Increase retries to recover from transient errors",
            expected_benefit="Improve success rate by recovering temporary failures"
        )

    elif strategy == Strategy.DECREASE_BATCH_SIZE:
        new_params["batch_size"] = max(
            current_params["batch_size"] - 1,
            PARAM_LIMITS["batch_size"]["min"]
        )
        return ParameterProposal(
            strategy=strategy,
            new_params=new_params,
            justification="Reduce batch size to decrease load and latency",
            expected_benefit="Lower latency and resource contention"
        )

    elif strategy == Strategy.RESET_PARAMETERS:
        new_params = DEFAULT_PARAMS.copy()
        return ParameterProposal(
            strategy=strategy,
            new_params=new_params,
            justification="Reset to default parameters (previous adjustments may have caused issues)",
            expected_benefit="Return to known-good baseline configuration"
        )

    elif strategy == Strategy.FALLBACK_EXECUTION:
        # For fallback, we just flag but don't change params
        # (actual fallback would involve model selection, routing changes, etc.)
        return ParameterProposal(
            strategy=strategy,
            new_params=new_params,
            justification="Try alternative execution path (fallback model/routing)",
            expected_benefit="Avoid systematic failures in primary path"
        )

    else:  # ESCALATE_HUMAN
        return ParameterProposal(
            strategy=strategy,
            new_params=new_params,
            justification="Issue requires human investigation",
            expected_benefit="Expert analysis and manual intervention"
        )


# ============================================================================
# 4. 実行・測定 (Execute with New Parameters and Measure)
# ============================================================================

def execute_and_measure(
    prompt: str,
    new_params: Dict[str, Any],
    previous_metric: Dict[str, Any]
) -> Tuple[ExecutionResult, ImprovementMetrics]:
    """
    新しいパラメータで実行 & メトリクス測定

    Note: This is a simulation for Phase 4c design validation.
    In production, this would call call_claude_ask() from Commander.
    """

    # Simulate execution
    import random

    # In production: result = call_claude_ask(prompt, **new_params)
    # For now, simulate based on parameters
    simulated_success = random.random() < 0.85  # 85% baseline
    simulated_latency = 6000 + (new_params["timeout_sec"] - 30) * 100  # rough correlation

    execution_result = ExecutionResult(
        success=simulated_success,
        latency_ms=simulated_latency,
        error_category=None if simulated_success else "runtime_error",
        run_id=f"loopheal_{datetime.now(timezone.utc).isoformat()}"
    )

    # Measure improvement
    prev_success = previous_metric.get("success", False)
    prev_latency = previous_metric.get("latency_ms", 10000)

    improvements = ImprovementMetrics(
        success_rate_improved=execution_result.success and not prev_success,
        latency_improved=execution_result.latency_ms < prev_latency,
        no_regression=execution_result.latency_ms < prev_latency * 1.5,
        overall_improved=(execution_result.success and not prev_success) or \
                        (execution_result.latency_ms < prev_latency)
    )

    return execution_result, improvements


# ============================================================================
# 5. 判定・保存 (Decide and Persist)
# ============================================================================

def decide_action(
    improvements: ImprovementMetrics,
    strategy: Strategy
) -> Decision:
    """改善判定 → 次のアクション"""

    if improvements.overall_improved:
        # Success: improved at least one metric
        return Decision.KEEP_NEW_PARAMS

    elif improvements.no_regression:
        # Partial improvement: no major degradation
        return Decision.ACCEPT_WITH_CAUTION

    else:
        # No improvement: try next strategy
        return Decision.TRY_NEXT_STRATEGY


def persist_parameters(
    new_params: Dict[str, Any],
    action: LoopHealAction,
    history_file: str = "reports/nostall_os/loopheal/params_history.json"
) -> Path:
    """パラメータをファイルに保存"""

    history_path = Path(history_file)
    history_path.parent.mkdir(parents=True, exist_ok=True)

    # Load existing history or create new
    history = {"version": "v01", "entries": []}
    if history_path.exists():
        try:
            with open(history_path, "r", encoding="utf-8", errors="replace") as f:
                history = json.load(f)
        except:
            pass

    # Add new entry
    entry = {
        "timestamp": action.timestamp,
        "alert_type": action.alert.alert_type,
        "strategy": action.strategy.value,
        "parameters": action.new_params,
        "decision": action.decision.value,
        "improvement_metrics": asdict(action.metrics),
    }
    history["entries"].append(entry)

    # Write back
    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)

    return history_path


def load_current_parameters(
    history_file: str = "reports/nostall_os/loopheal/params_history.json"
) -> Dict[str, Any]:
    """Load most recent accepted parameters from history"""

    path = Path(history_file)
    if not path.exists():
        return DEFAULT_PARAMS.copy()

    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            history = json.load(f)
            entries = history.get("entries", [])

            # Find most recent KEEP_NEW_PARAMS decision
            for entry in reversed(entries):
                if entry.get("decision") == Decision.KEEP_NEW_PARAMS.value:
                    return entry.get("parameters", DEFAULT_PARAMS.copy())
    except:
        pass

    return DEFAULT_PARAMS.copy()


def check_parameter_limits(params: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Check if parameters are at limits and cannot be tuned further
    Returns: (is_at_limit, reason)
    """
    limits_hit = []

    if params["timeout_sec"] >= PARAM_LIMITS["timeout_sec"]["max"]:
        limits_hit.append("timeout_sec at max (120s)")

    if params["max_retries"] >= PARAM_LIMITS["max_retries"]["max"]:
        limits_hit.append("max_retries at max (10)")

    if params["batch_size"] <= PARAM_LIMITS["batch_size"]["min"]:
        limits_hit.append("batch_size at min (1)")

    if limits_hit:
        return True, "; ".join(limits_hit)

    return False, ""


def log_escalation(alert: Alert, reason: str, logger: logging.Logger) -> None:
    """Log an escalation event with full context"""
    logger.warning(
        f"ESCALATE_HUMAN: alert={alert.alert_type} "
        f"severity={alert.severity} "
        f"reason={reason} "
        f"observed={alert.observed_value} "
        f"threshold={alert.threshold}"
    )


# ============================================================================
# Main LoopHeal Workflow
# ============================================================================

def run_loopheal(
    watchdog_report: str = "reports/nostall_os/watchdog/watchdog_report.json",
    metrics_file: str = "reports/nostall_os/batch_optimizer/metrics_history.jsonl"
) -> List[LoopHealAction]:
    """
    実行: WatchDog Alert を読み込む → 戦略選択 → パラメータ提案 → 判定・保存
    """

    print("=" * 80)
    print("LoopHeal v01 - PDCA Automation System")
    print("=" * 80)
    print()

    # Setup escalation logger
    escalation_logger = setup_escalation_logger()

    # Phase 1: Load alerts
    alerts, raw_alerts = load_watchdog_report(watchdog_report)
    print(f"[LoopHeal] Loaded {len(alerts)} alerts from WatchDog report")

    if not alerts:
        print("[LoopHeal] No alerts to process - system is healthy")
        return []

    # Load metrics history for context
    metrics_history = []
    try:
        with open(metrics_file, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.strip():
                    try:
                        metrics_history.append(json.loads(line))
                    except:
                        pass
    except:
        pass

    # Get current parameters
    current_params = load_current_parameters()
    print(f"[LoopHeal] Current parameters: {current_params}")
    print()

    # Phase 2: Prioritize alerts
    prioritized_alerts = classify_alert_priority(alerts)
    print(f"[LoopHeal] Processing alerts by priority (CRITICAL > WARNING > INFO)")
    print()

    actions = []

    # Process each alert
    for alert in prioritized_alerts:
        print(f"[{alert.severity}] {alert.alert_type}")
        print(f"  Message: {alert.message}")
        print()

        # Phase 3: Select strategy (with limit checking)
        strategy, escalation_reason = select_strategy(alert, metrics_history, current_params)
        print(f"  Strategy: {strategy.value}")

        if escalation_reason:
            print(f"  Reason: {escalation_reason}")
            log_escalation(alert, escalation_reason, escalation_logger)

        # Phase 4: Propose parameters
        proposal = propose_parameters(strategy, current_params)
        print(f"  Justification: {proposal.justification}")
        print(f"  Expected benefit: {proposal.expected_benefit}")
        print(f"  New params: {proposal.new_params}")
        print()

        # Handle ESCALATE_HUMAN directly
        if strategy == Strategy.ESCALATE_HUMAN:
            decision = Decision.ESCALATE
            improvements = ImprovementMetrics(
                success_rate_improved=False,
                latency_improved=False,
                no_regression=False,
                overall_improved=False
            )
            print(f"  Decision: ESCALATE (requires human intervention)")
        else:
            # Phase 5: Simulate execution and measure
            previous_metric = metrics_history[-1] if metrics_history else {}
            execution_result, improvements = execute_and_measure(
                "test prompt",  # In production, get actual prompt
                proposal.new_params,
                previous_metric
            )

            print(f"  Execution result:")
            print(f"    Success: {execution_result.success}")
            print(f"    Latency: {execution_result.latency_ms:.1f}ms")

            # Phase 6: Decide
            decision = decide_action(improvements, strategy)
            print(f"  Decision: {decision.value}")

        # Phase 7: Create action record
        action = LoopHealAction(
            alert=alert,
            strategy=strategy,
            new_params=proposal.new_params,
            decision=decision,
            metrics=improvements,
            timestamp=datetime.now(timezone.utc).isoformat() + "Z"
        )
        actions.append(action)

        # Phase 8: Persist if improved
        if decision == Decision.KEEP_NEW_PARAMS:
            persist_parameters(proposal.new_params, action)
            current_params = proposal.new_params
            print(f"  [OK] Parameters saved and will be used for next execution")
        elif decision == Decision.ACCEPT_WITH_CAUTION:
            persist_parameters(proposal.new_params, action)
            current_params = proposal.new_params
            print(f"  [~] Partial improvement accepted")
        elif decision == Decision.ESCALATE:
            persist_parameters(proposal.new_params, action)
            print(f"  [!] ESCALATED - Logged to escalations.log")
        else:
            print(f"  [X] No improvement, will try next strategy on next alert")

        print()

    print("=" * 80)
    print(f"LoopHeal complete: {len(actions)} actions processed")
    print("=" * 80)

    return actions


# ============================================================================
# Report Generation
# ============================================================================

def generate_loopheal_report(
    actions: List[LoopHealAction]
) -> Dict[str, Any]:
    """Generate LoopHeal execution report"""

    decisions = [a.decision for a in actions]
    kept_params = sum(1 for d in decisions if d == Decision.KEEP_NEW_PARAMS)
    tried_next = sum(1 for d in decisions if d == Decision.TRY_NEXT_STRATEGY)

    return {
        "loopheal_version": "v01",
        "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
        "actions_processed": len(actions),
        "decisions": {
            "keep_new_params": kept_params,
            "accept_with_caution": sum(1 for d in decisions if d == Decision.ACCEPT_WITH_CAUTION),
            "try_next_strategy": tried_next,
            "escalate": sum(1 for d in decisions if d == Decision.ESCALATE),
        },
        "actions": [
            {
                "alert_type": a.alert.alert_type,
                "strategy": a.strategy.value,
                "decision": a.decision.value,
                "new_parameters": a.new_params,
                "improvements": asdict(a.metrics),
                "timestamp": a.timestamp,
            }
            for a in actions
        ],
    }


def write_report(
    report: Dict[str, Any],
    output_file: str = "reports/nostall_os/loopheal/loopheal_report.json"
) -> Path:
    """Write LoopHeal report to file"""

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    return output_path


# ============================================================================
# CLI Interface
# ============================================================================

def main():
    """Run LoopHeal and save reports"""

    actions = run_loopheal()

    report = generate_loopheal_report(actions)
    report_file = write_report(report)

    print()
    print(f"[OK] Report saved: {report_file}")


if __name__ == "__main__":
    main()
