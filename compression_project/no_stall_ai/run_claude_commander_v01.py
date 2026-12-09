#!/usr/bin/env python3
"""
run_claude_commander_v01.py - Commander integration for Claude CLI with NoStall OS
Orchestrates: Manifest + Events → Audit → BatchOptimizer feedback
Implements the ask command surface from NOSTALL_OS_SPEC_V01
"""

import subprocess
import json
import time
import hashlib
import platform
import sys
from dataclasses import dataclass
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
from datetime import datetime, timezone
import uuid
import statistics
import argparse


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ClaudeResult:
    """Raw result from running Claude CLI"""
    exit_code: int
    latency_ms: float
    stdout_head: str
    stderr: str
    attempt: int = 1


@dataclass
class JudgeResult:
    """Judgment result with error taxonomy classification"""
    success: bool
    error_category: Optional[str]
    reason_code: Optional[str]
    latency_class: str
    total_attempts: int = 1
    total_latency_ms: float = 0.0


# ============================================================================
# Error Taxonomy
# ============================================================================

ERROR_TAXONOMY = {
    "input_error": {
        "severity": "error",
        "retryable": False,
        "reason_codes": ["assertion_error", "invalid_manifest", "schema_violation"],
    },
    "runtime_error": {
        "severity": "error",
        "retryable": True,
        "reason_codes": ["timeout", "rate_limit", "assertion_error"],
    },
    "tool_error": {
        "severity": "error",
        "retryable": True,
        "reason_codes": ["import_error", "type_error"],
    },
    "integration_error": {
        "severity": "error",
        "retryable": True,
        "reason_codes": ["policy_conflict", "routing_policy_violation"],
    },
    "unknown_error": {
        "severity": "warning",
        "retryable": True,
        "reason_codes": ["unknown_error"],
    },
}


# ============================================================================
# Event Schema v01
# ============================================================================

def create_event(
    run_id: str,
    event_type: str,
    state_from: str,
    state_to: str,
    reason_code: Optional[str] = None,
    severity: str = "info",
    actor: str = "system",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create an event_schema_v01 compliant event"""
    return {
        "event_version": "event_schema_v01",
        "event_id": str(uuid.uuid4()),
        "run_id": run_id,
        "event_time_utc": datetime.now(timezone.utc).isoformat() + "Z",
        "event_type": event_type,
        "state_from": state_from,
        "state_to": state_to,
        "reason_code": reason_code,
        "severity": severity,
        "actor": actor,
        "metadata": metadata or {},
    }


# ============================================================================
# Run Manifest v01
# ============================================================================

def create_manifest(
    run_id: str,
    workflow: str,
    input_prompt: str,
    final_state: str,
    result_summary: Dict[str, Any],
    events: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Create a run_manifest_v01 compliant manifest"""
    input_digest = hashlib.sha256(input_prompt.encode()).hexdigest()[:16]
    runtime_fingerprint = f"{platform.system()}-{platform.machine()}-python{platform.python_version()}"

    return {
        "manifest_version": "run_manifest_v01",
        "run_id": run_id,
        "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
        "command_surface": "ask",
        "workflow": workflow,
        "input_digest": input_digest,
        "input_length": len(input_prompt),
        "runtime_fingerprint": runtime_fingerprint,
        "policy_set_version": "v01",
        "result_summary": result_summary,
        "final_state": final_state,
        "event_count": len(events),
        "exit_code": result_summary.get("exit_code"),
    }


# ============================================================================
# Claude CLI Execution
# ============================================================================

def run_claude(prompt: str, timeout_sec: int = 30) -> ClaudeResult:
    """Execute Claude CLI once"""
    start_time = time.time()

    try:
        result = subprocess.run(
            ["claude", prompt],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            encoding='utf-8',
            errors='replace',
        )
        exit_code = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except subprocess.TimeoutExpired:
        exit_code = 124
        stdout = ""
        stderr = "timeout"
    except Exception as e:
        exit_code = -1
        stdout = ""
        stderr = str(e)

    latency_ms = (time.time() - start_time) * 1000
    stdout_head = stdout[:200].replace("\n", " ")

    return ClaudeResult(
        exit_code=exit_code,
        latency_ms=latency_ms,
        stdout_head=stdout_head,
        stderr=stderr,
    )


# stderr に含まれていれば一時障害（再試行対象）とみなすキーワード
RATE_LIMIT_MARKERS = (
    "rate limit",
    "rate_limit",
    "ratelimit",
    "rate-limit",
    "too many requests",
    "429",
    "overloaded",
)
NETWORK_ERROR_MARKERS = (
    "connection",
    "network",
    "econnreset",
    "econnrefused",
    "etimedout",
    "temporarily unavailable",
    "service unavailable",
    "bad gateway",
    "502",
    "503",
    "504",
    "name resolution",
    "getaddrinfo",
)


def judge(result: ClaudeResult) -> JudgeResult:
    """Judge with error_taxonomy_v01 classification"""
    success = result.exit_code == 0

    error_category = None
    reason_code = None

    if not success:
        stderr_lower = result.stderr.lower()

        # 既知の一時障害（タイムアウト・レート制限・通信エラー）を先に判定する。
        # 応答時間だけで input_error と断定すると、即座に返る一時障害が
        # 再試行されずに打ち切られるため（PR #4 Codex レビュー指摘）。
        if "timeout" in stderr_lower or "timed out" in stderr_lower or result.exit_code == 124:
            error_category = "runtime_error"
            reason_code = "timeout"
        elif result.exit_code == 429 or any(k in stderr_lower for k in RATE_LIMIT_MARKERS):
            error_category = "runtime_error"
            reason_code = "rate_limit"
        elif any(k in stderr_lower for k in NETWORK_ERROR_MARKERS):
            error_category = "tool_error"
            reason_code = "import_error"
        elif "permission" in stderr_lower or "auth" in stderr_lower:
            error_category = "integration_error"
            reason_code = "policy_conflict"
        elif result.latency_ms <= 5000 and stderr_lower:
            # 既知の一時障害に当たらない即時失敗だけを入力エラーとみなす
            error_category = "input_error"
            reason_code = "assertion_error"
        else:
            error_category = "unknown_error"
            reason_code = "unknown_error"

    if result.latency_ms < 2000:
        latency_class = "fast"
    elif result.latency_ms <= 10000:
        latency_class = "normal"
    else:
        latency_class = "slow"

    return JudgeResult(
        success=success,
        error_category=error_category,
        reason_code=reason_code,
        latency_class=latency_class,
    )


def should_retry(error_category: Optional[str]) -> bool:
    """Check if error is retryable per taxonomy"""
    if error_category is None:
        return False
    return ERROR_TAXONOMY.get(error_category, {}).get("retryable", False)


def run_claude_with_retry(prompt: str, max_retries: int = 3, timeout_sec: int = 30) -> Tuple[ClaudeResult, int]:
    """Execute Claude CLI with retry strategy based on error taxonomy"""
    attempt = 0
    last_result = None

    while True:
        attempt += 1
        result = run_claude(prompt, timeout_sec=timeout_sec)
        result.attempt = attempt
        last_result = result

        judge_result = judge(result)

        if judge_result.success:
            return result, attempt

        if not should_retry(judge_result.error_category) or attempt >= max_retries:
            return result, attempt

        delay_ms = 1000 * (2 ** (attempt - 1))
        time.sleep(delay_ms / 1000.0)


# ============================================================================
# Audit Logic
# ============================================================================

def validate_manifest(manifest: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Validate run_manifest_v01 compliance"""
    violations = []

    required_fields = [
        "manifest_version", "run_id", "timestamp_utc", "command_surface",
        "workflow", "final_state", "result_summary"
    ]

    for field in required_fields:
        if field not in manifest:
            violations.append({
                "field": field,
                "severity": "critical",
                "message": f"Missing required field: {field}",
                "code": "missing_field",
            })

    if manifest.get("manifest_version") != "run_manifest_v01":
        violations.append({
            "field": "manifest_version",
            "severity": "critical",
            "message": f"Invalid manifest_version: {manifest.get('manifest_version')}",
            "code": "invalid_version",
        })

    valid_states = ["completed", "failed", "held", "stopped"]
    if manifest.get("final_state") not in valid_states:
        violations.append({
            "field": "final_state",
            "severity": "critical",
            "message": f"Invalid final_state: {manifest.get('final_state')}",
            "code": "invalid_state",
        })

    result_summary = manifest.get("result_summary", {})
    if "exit_code" not in result_summary:
        violations.append({
            "field": "result_summary.exit_code",
            "severity": "critical",
            "message": "Missing exit_code in result_summary",
            "code": "missing_exit_code",
        })

    is_valid = len([v for v in violations if v.get("severity") == "critical"]) == 0
    return is_valid, violations


def validate_events(events: List[Dict[str, Any]]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Validate event_schema_v01 compliance"""
    violations = []

    if not events:
        violations.append({
            "field": "events",
            "severity": "critical",
            "message": "No events found",
            "code": "no_events",
        })
        return False, violations

    actual_event_types = [e.get("event_type") for e in events]
    has_terminal = any(et in actual_event_types for et in ["run_completed", "run_failed"])
    if not has_terminal:
        violations.append({
            "field": "events",
            "severity": "critical",
            "message": "No terminal event (run_completed or run_failed)",
            "code": "missing_terminal_event",
        })

    for i, event in enumerate(events):
        required_fields = ["event_version", "event_id", "event_type", "state_from", "state_to"]
        for field in required_fields:
            if field not in event:
                violations.append({
                    "field": f"events[{i}].{field}",
                    "severity": "warning",
                    "message": f"Missing field in event {i}",
                    "code": "missing_event_field",
                })

    is_valid = len([v for v in violations if v.get("severity") == "critical"]) == 0
    return is_valid, violations


def audit_manifest_and_events(
    manifest: Dict[str, Any],
    events: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Perform comprehensive audit"""

    manifest_valid, manifest_violations = validate_manifest(manifest)
    events_valid, events_violations = validate_events(events)

    all_violations = manifest_violations + events_violations

    error_taxonomy_aligned = True
    result_summary = manifest.get("result_summary", {})
    if not result_summary.get("success"):
        error_category = result_summary.get("error_category")

        valid_categories = [
            "input_error", "runtime_error", "tool_error",
            "integration_error", "unknown_error"
        ]

        if error_category and error_category not in valid_categories:
            all_violations.append({
                "field": "result_summary.error_category",
                "severity": "warning",
                "message": f"Unknown error_category: {error_category}",
                "code": "unknown_error_category",
            })
            error_taxonomy_aligned = False

    reason_codes = set()
    for violation in all_violations:
        reason_codes.add(violation.get("code", "unknown"))

    recommended_actions = []

    if manifest.get("final_state") == "failed" and result_summary.get("error_category") == "runtime_error":
        recommended_actions.append({
            "action_code": "retry_eligible",
            "description": "This failure is retryable (runtime_error)",
            "next_step": "Execute replay with --retry-enabled",
        })

    if manifest.get("final_state") == "completed":
        recommended_actions.append({
            "action_code": "audit_passed",
            "description": "Execution succeeded, eligible for logging to BatchOptimizer",
            "next_step": "Send metrics to BatchOptimizer",
        })

    return {
        "manifest_valid": manifest_valid,
        "events_valid": events_valid,
        "schema_compliant": manifest_valid and events_valid,
        "error_taxonomy_aligned": error_taxonomy_aligned,
        "violations": all_violations,
        "reason_codes": list(reason_codes),
        "recommended_actions": recommended_actions,
    }


def create_audit_report(
    run_id: str,
    manifest: Dict[str, Any],
    events: List[Dict[str, Any]],
    validation_results: Dict[str, Any],
) -> Dict[str, Any]:
    """Create audit_report_v01 compliant report"""

    critical_issues = [v for v in validation_results.get("violations", [])
                      if v.get("severity") == "critical"]
    result = "fail" if critical_issues else "pass"

    return {
        "audit_report_version": "audit_report_v01",
        "audit_id": str(uuid.uuid4())[:8],
        "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
        "run_id": run_id,
        "result": result,
        "reason_codes": validation_results.get("reason_codes", []),
        "severity_summary": {
            "critical": len([v for v in validation_results.get("violations", [])
                           if v.get("severity") == "critical"]),
            "warning": len([v for v in validation_results.get("violations", [])
                          if v.get("severity") == "warning"]),
        },
        "violations": validation_results.get("violations", []),
        "evidence_refs": {
            "manifest_valid": validation_results.get("manifest_valid", False),
            "events_valid": validation_results.get("events_valid", False),
            "schema_compliant": validation_results.get("schema_compliant", False),
            "error_taxonomy_aligned": validation_results.get("error_taxonomy_aligned", False),
        },
        "recommended_actions": validation_results.get("recommended_actions", []),
    }


# ============================================================================
# File I/O
# ============================================================================

def write_manifest_and_events(
    manifest: Dict[str, Any],
    events: List[Dict[str, Any]],
    output_dir: str = "reports/nostall_os/run",
) -> Tuple[Path, Path]:
    """Write manifest and events to output directory"""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    run_id = manifest["run_id"]

    manifest_file = output_path / f"{run_id}_manifest.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    events_file = output_path / f"{run_id}_events.jsonl"
    with open(events_file, "w", encoding="utf-8") as f:
        for event in events:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    return manifest_file, events_file


def write_audit_report(
    audit_report: Dict[str, Any],
    output_dir: str = "reports/nostall_os/audit",
) -> Path:
    """Write audit report to file"""

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    run_id = audit_report.get("run_id", "unknown")
    report_file = output_path / f"{run_id}_audit_report.json"

    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(audit_report, f, indent=2, ensure_ascii=False)

    return report_file


# ============================================================================
# Operation Classification
# ============================================================================

def classify_operation_type(prompt: str) -> str:
    """
    Heuristically classify operation type from prompt text.
    This enables operation-specific parameter tuning in WatchDog/LoopHeal.

    Supports: code_fix, code_generate, summarize, edit, repair, unknown

    Keyword matching priority:
    1. code_fix: fix, bug, error, broken, issue, patch
    2. code_generate: write, generate, create, implement
    3. summarize: summarize, summary, tldr, abstract, shorten
    4. edit: edit, modify, change, update, refactor
    5. repair: repair, restore, recover, rebuild
    6. unknown: (default)
    """
    # Load learned mapping from operation_mapping.json (cached)
    from pathlib import Path
    import json

    if not hasattr(classify_operation_type, '_mapping_loaded'):
        mapping_file = Path("operation_mapping.json")
        classify_operation_type._mapping = {}
        classify_operation_type._mapping_loaded = True

        if mapping_file.exists():
            try:
                with open(mapping_file, "r", encoding="utf-8") as f:
                    classify_operation_type._mapping = json.load(f)
            except Exception:
                pass

    mapping = classify_operation_type._mapping
    prompt_lower = prompt.lower()

    # Strategy 1: Exact match in learned mapping
    if prompt in mapping:
        return mapping[prompt]

    # Strategy 2: Prefix/substring match in learned mapping
    for learned_prompt, operation in mapping.items():
        if learned_prompt in prompt:
            return operation
        if prompt in learned_prompt:  # Also check reverse
            return operation

    # Strategy 3: Heuristic fallback (for novel prompts)
    # Repair: Explicit repair keywords
    repair_keywords = ["repair", "restore", "recover", "rebuild", "patch", "stabilize", "prevent", "adjust", "correct", "normalize"]
    if any(kw in prompt_lower for kw in repair_keywords):
        return "repair"

    # Parse errors typically need repair
    if any(kw in prompt_lower for kw in ["parse error", "malformed"]):
        return "repair"

    # Code_fix: Schema, validation, config issues
    code_fix_keywords = [
        "schema", "validate", "validation", "tighten", "json",
        "config", "guard", "trailing comma", "optional fields",
        "missing fields", "type mismatch", "agent framework",
        "overview", "docs", "documentation", "official", "github"
    ]
    if any(kw in prompt_lower for kw in code_fix_keywords):
        return "code_fix"

    # Code_generate: Write/generate/create when explicit
    if any(kw in prompt_lower for kw in ["write code", "generate code", "create new", "implement new"]):
        return "code_generate"

    # Summarize
    if any(kw in prompt_lower for kw in ["summarize", "summary", "tldr", "abstract", "shorten"]):
        return "summarize"

    # Edit
    if any(kw in prompt_lower for kw in ["edit", "modify", "change", "update", "refactor"]):
        return "edit"

    # Default
    return "unknown"


# ============================================================================
# BatchOptimizer Integration
# ============================================================================

class BatchOptimizer:
    """Standalone BatchOptimizer for parameter tuning"""

    def __init__(self, storage_dir: str = "reports/nostall_os/batch_optimizer"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.metrics_file = self.storage_dir / "metrics_history.jsonl"
        self.params_file = self.storage_dir / "parameters.json"

    def record_metrics(self, metrics_dict: Dict[str, Any]) -> None:
        """Record batch execution metrics"""
        with open(self.metrics_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(metrics_dict, ensure_ascii=False) + "\n")

    def get_report(self) -> Dict[str, Any]:
        """Generate optimization report"""
        if not self.metrics_file.exists():
            return {"status": "no_data"}

        recent_metrics = []
        with open(self.metrics_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
            for line in lines[-20:]:
                try:
                    recent_metrics.append(json.loads(line))
                except json.JSONDecodeError:
                    pass

        if not recent_metrics:
            return {"status": "no_data"}

        success_rates = [100 if m.get("success") else 0 for m in recent_metrics]
        latencies = [m.get("latency_ms", 0) for m in recent_metrics if m.get("latency_ms")]

        if not latencies:
            return {"status": "no_data"}

        return {
            "status": "optimized",
            "metrics_collected": len(recent_metrics),
            "performance": {
                "avg_success_rate": round(statistics.mean(success_rates), 1),
                "avg_latency_ms": round(statistics.mean(latencies), 1),
                "p95_latency_ms": round(sorted(latencies)[int(len(latencies) * 0.95)] if len(latencies) > 0 else 0, 1),
            },
        }


# ============================================================================
# Main Workflow
# ============================================================================

def call_claude_ask(prompt: str, max_retries: int = 3, timeout_sec: int = 30) -> Tuple[Dict[str, Any], Path, Path]:
    """Execute Claude ask workflow with manifest, events, and audit"""
    run_id = str(uuid.uuid4())[:8]
    events: List[Dict[str, Any]] = []

    events.append(create_event(run_id, "run_started", "initialized", "running"))

    result, total_attempts = run_claude_with_retry(prompt, max_retries=max_retries, timeout_sec=timeout_sec)
    judge_result = judge(result)

    if total_attempts > 1:
        for i in range(total_attempts - 1):
            events.append(
                create_event(
                    run_id,
                    "retry_requested",
                    "running",
                    "retrying",
                    reason_code=judge_result.reason_code,
                    metadata={"attempt": i + 1},
                )
            )

    if judge_result.success:
        events.append(
            create_event(run_id, "run_completed", "running", "completed")
        )
        final_state = "completed"
    else:
        severity = ERROR_TAXONOMY.get(judge_result.error_category, {}).get("severity", "error")
        events.append(
            create_event(
                run_id,
                "run_failed",
                "running",
                "failed",
                reason_code=judge_result.reason_code,
                severity=severity,
            )
        )
        final_state = "failed"

    result_summary = {
        "exit_code": result.exit_code,
        "latency_ms": round(result.latency_ms, 1),
        "total_attempts": total_attempts,
        "success": judge_result.success,
        "error_category": judge_result.error_category,
        "reason_code": judge_result.reason_code,
        "stdout_head": result.stdout_head,
    }

    manifest = create_manifest(
        run_id=run_id,
        workflow="ask",
        input_prompt=prompt,
        final_state=final_state,
        result_summary=result_summary,
        events=events,
    )

    manifest_file, events_file = write_manifest_and_events(manifest, events)

    return manifest, manifest_file, events_file


def main():
    """Main Commander workflow"""
    parser = argparse.ArgumentParser(
        description="Claude CLI Commander v01 - Integrated ask workflow with audit and optimization"
    )
    parser.add_argument("prompt", nargs="?", default="", help="Prompt to send to Claude")
    parser.add_argument("--workflow", default="ask", help="Workflow type (default: ask)")
    parser.add_argument("--max-retries", type=int, default=3, help="Maximum retry attempts")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout per attempt in seconds")
    parser.add_argument("--skip-audit", action="store_true", help="Skip audit report generation")
    parser.add_argument("--skip-optimizer", action="store_true", help="Skip batch optimizer logging")
    parser.add_argument("--json-output", action="store_true", help="Output as JSON")

    args = parser.parse_args()

    if not args.prompt:
        parser.print_help()
        return 1

    print("=" * 80)
    print("Claude CLI Commander v01")
    print("=" * 80)
    print()

    # Execute workflow
    manifest, manifest_file, events_file = call_claude_ask(
        args.prompt,
        max_retries=args.max_retries,
        timeout_sec=args.timeout
    )

    run_id = manifest["run_id"]
    result_summary = manifest["result_summary"]

    print(f"[CommanderAsk] Run ID:        {run_id}")
    print(f"[CommanderAsk] Final State:   {manifest['final_state'].upper()}")
    print(f"[CommanderAsk] Latency:       {result_summary['latency_ms']:.1f}ms")
    print(f"[CommanderAsk] Exit Code:     {result_summary['exit_code']}")
    print()

    # Audit phase
    if not args.skip_audit:
        print("[CommanderAsk] Running audit...")

        events = []
        with open(events_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    events.append(json.loads(line))

        validation_results = audit_manifest_and_events(manifest, events)
        audit_report = create_audit_report(run_id, manifest, events, validation_results)

        audit_file = write_audit_report(audit_report)

        print(f"[CommanderAsk] Audit Result:  {audit_report['result'].upper()}")
        print(f"[CommanderAsk] Violations:    "
              f"{audit_report['severity_summary']['critical']} critical, "
              f"{audit_report['severity_summary']['warning']} warning")
        print()

        if args.json_output:
            print(json.dumps(audit_report, indent=2, ensure_ascii=False))
            return 0 if audit_report["result"] == "pass" else 1

        if audit_report["violations"]:
            print("VIOLATIONS:")
            for v in audit_report["violations"]:
                print(f"  [{v['severity'].upper()}] {v['message']}")
            print()

        if audit_report["recommended_actions"]:
            print("RECOMMENDED ACTIONS:")
            for action in audit_report["recommended_actions"]:
                print(f"  - {action['description']}")
            print()

        print(f"[OK] Audit report: {audit_file}")
    else:
        audit_report = None

    # BatchOptimizer logging
    if not args.skip_optimizer:
        print("[CommanderAsk] Logging to BatchOptimizer...")

        optimizer = BatchOptimizer()

        # Classify operation from prompt (heuristic-based for now)
        operation = classify_operation_type(args.prompt)

        metrics_dict = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat() + "Z",
            "run_id": run_id,
            "operation": operation,
            "success": result_summary["success"],
            "latency_ms": result_summary["latency_ms"],
            "exit_code": result_summary["exit_code"],
            "error_category": result_summary["error_category"],
            "reason_code": result_summary["reason_code"],
        }

        optimizer.record_metrics(metrics_dict)
        report = optimizer.get_report()

        if report.get("status") == "optimized":
            print(f"[CommanderAsk] Performance:")
            perf = report.get("performance", {})
            print(f"  - Avg success rate: {perf.get('avg_success_rate', 'N/A')}%")
            print(f"  - Avg latency:     {perf.get('avg_latency_ms', 'N/A')}ms")
        print()

    print(f"[OK] Manifest:    {manifest_file}")
    print(f"[OK] Events:      {events_file}")

    return 0 if manifest["final_state"] == "completed" else 1


if __name__ == "__main__":
    sys.exit(main())
