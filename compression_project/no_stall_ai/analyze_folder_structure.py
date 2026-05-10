#!/usr/bin/env python3
"""
analyze_folder_structure.py - NoStall フォルダ構造の詳細分析

ディレクトリツリー、ファイル用途、データフロー、改善ポイントをまとめます。
"""

import os
import json
from pathlib import Path
from collections import defaultdict
from typing import Dict, List, Tuple


# ============================================================================
# File Classification
# ============================================================================

FILE_CATEGORIES = {
    "Core Pipeline": [
        "run_claude_commander_v01.py",
        "run_watchdog_v01.py",
        "run_loopheal_v01.py",
    ],
    "Utilities": [
        "classify_operation_type",
        "monitor_escalations.py",
        "build_operation_mapping.py",
        "verify_operation_classification.py",
        "analyze_growth.py",
    ],
    "Tests": [
        "test_integration_1_4c.py",
        "test_loopheal_v01.py",
    ],
    "Data/Config": [
        "*.json",
        "*.jsonl",
        "*.yaml",
        "*.yml",
        "operation_mapping.json",
    ],
    "Documentation": [
        "*.md",
        "README",
        "CHANGELOG",
    ],
}


# ============================================================================
# Structure Analysis
# ============================================================================

def scan_directory(root_path: str = ".") -> Dict:
    """Scan directory and categorize files"""
    root = Path(root_path)
    structure = {
        "files_by_type": defaultdict(list),
        "files_by_category": defaultdict(list),
        "directories": [],
        "total_files": 0,
        "total_dirs": 0,
    }

    for path in sorted(root.rglob("*")):
        # Skip hidden and test dirs
        if any(part.startswith(".") for part in path.parts):
            continue
        if "__pycache__" in path.parts:
            continue
        if "pytest" in path.parts:
            continue

        if path.is_dir():
            structure["directories"].append(str(path.relative_to(root)))
            structure["total_dirs"] += 1

        elif path.is_file():
            structure["total_files"] += 1
            suffix = path.suffix
            structure["files_by_type"][suffix].append(str(path.relative_to(root)))

    return structure


def categorize_files(structure: Dict) -> Dict:
    """Categorize files by purpose"""
    categorized = defaultdict(list)

    for file_path in structure["files_by_type"].get(".py", []):
        for category, keywords in FILE_CATEGORIES.items():
            for keyword in keywords:
                if keyword in file_path:
                    categorized[category].append(file_path)
                    break
        else:
            categorized["Other"].append(file_path)

    return dict(categorized)


# ============================================================================
# Report Generation
# ============================================================================

def generate_report(root_path: str = "."):
    """Generate detailed folder structure report"""
    print("\n" + "=" * 100)
    print("NOSTALL FOLDER STRUCTURE ANALYSIS")
    print("=" * 100)
    print()

    # Scan
    structure = scan_directory(root_path)
    categorized = categorize_files(structure)

    # Overall stats
    print("OVERALL STATISTICS")
    print("-" * 100)
    print(f"Total directories: {structure['total_dirs']}")
    print(f"Total files: {structure['total_files']}")
    print()

    # File types distribution
    print("FILE TYPES DISTRIBUTION")
    print("-" * 100)
    for ext in sorted(structure["files_by_type"].keys()):
        count = len(structure["files_by_type"][ext])
        print(f"  {ext:15s}: {count:3d} files")
    print()

    # Core components
    print("CORE COMPONENTS (Pipeline)")
    print("-" * 100)
    for file in categorized.get("Core Pipeline", []):
        print(f"  ✓ {file}")
    print()

    # Utilities
    print("UTILITIES & MONITORING")
    print("-" * 100)
    for file in categorized.get("Utilities", []):
        print(f"  ✓ {file}")
    print()

    # Tests
    print("TESTS")
    print("-" * 100)
    for file in categorized.get("Tests", []):
        print(f"  ✓ {file}")
    print()

    # Data sources
    print("DATA SOURCES (Metrics, Logs, Config)")
    print("-" * 100)
    data_files = structure["files_by_type"].get(".json", []) + \
                 structure["files_by_type"].get(".jsonl", []) + \
                 structure["files_by_type"].get(".yaml", [])
    for file in sorted(set(data_files)):
        print(f"  📊 {file}")
    print()

    # Directory structure
    print("DIRECTORY STRUCTURE")
    print("-" * 100)
    dirs_by_level = defaultdict(list)
    for dir_path in structure["directories"]:
        level = dir_path.count(os.sep)
        dirs_by_level[level].append(dir_path)

    for level in sorted(dirs_by_level.keys()):
        indent = "  " * level
        for dir_path in sorted(dirs_by_level[level]):
            dir_name = Path(dir_path).name
            print(f"{indent}📁 {dir_name}/")
    print()


# ============================================================================
# Data Flow Analysis
# ============================================================================

def analyze_dataflow():
    """Describe data flow and dependencies"""
    print("DATA FLOW & DEPENDENCIES")
    print("-" * 100)
    print()

    flow = """
    INPUT:
    ┌─────────────────────────────────┐
    │ ask-claude (user prompt)        │
    │ + config.yaml, params_history   │
    └──────────────┬──────────────────┘
                   ↓
    STAGE 1: COMMANDER (run_claude_commander_v01.py)
    ├─ classify_operation_type(prompt) → operation field
    ├─ Execute Claude API call
    ├─ Measure metrics: latency, success, error_category
    └─ Record to: pipeline_metrics.jsonl ✓ (NEW: with operation field)

              pipeline_metrics.jsonl
                   ↓
    STAGE 2: WATCHDOG (run_watchdog_v01.py)
    ├─ Load metrics from pipeline_metrics.jsonl
    ├─ check_success_rate()
    ├─ check_latency()
    ├─ check_error_patterns()
    ├─ check_consecutive_failures()
    └─ Generate alerts: watchdog_report.json ✓ (NEW: with operation field)

              watchdog_report.json
                   ↓
    STAGE 3: LOOPHEAL (run_loopheal_v01.py)
    ├─ Load alerts from watchdog_report.json
    ├─ select_strategy(alert, operation) ✓ (NEW: operation-aware)
    │  └─ code_fix + high_latency → INCREASE_TIMEOUT (priority)
    ├─ propose_parameters()
    ├─ test_improvement()
    └─ Record to: params_history.json + escalations.log

    MONITORING:
    ├─ monitor_escalations.py: Watch escalations.log → Desktop notification
    └─ analyze_growth.py: Compare before/after improvement (Week 2)

    REFERENCE:
    ├─ operation_mapping.json: Learned mapping (48 patterns)
    ├─ experience_db.jsonl: Historical labeled data (761 records)
    └─ config.yaml: System parameters
    """
    print(flow)
    print()


# ============================================================================
# Key Files Description
# ============================================================================

def describe_key_files():
    """Describe purpose of key files"""
    print("KEY FILES DESCRIPTION")
    print("-" * 100)
    print()

    descriptions = {
        "run_claude_commander_v01.py": {
            "purpose": "Execute Claude API, classify operation, record metrics",
            "input": "prompt (from ask-claude), config.yaml, params_history.json",
            "output": "pipeline_metrics.jsonl (with operation field)",
            "phase": "Tier 1 (Operation field added)",
        },
        "run_watchdog_v01.py": {
            "purpose": "Detect anomalies from metrics, generate alerts",
            "input": "pipeline_metrics.jsonl",
            "output": "watchdog_report.json (with operation field)",
            "phase": "Tier 2 (Operation field in alerts)",
        },
        "run_loopheal_v01.py": {
            "purpose": "Select strategy, tune parameters, measure improvement",
            "input": "watchdog_report.json",
            "output": "params_history.json, escalations.log",
            "phase": "Tier 3 (Operation-specific strategy selection)",
        },
        "build_operation_mapping.py": {
            "purpose": "Generate learned mapping from experience_db.jsonl",
            "input": "memory/experience_db.jsonl (761 labeled records)",
            "output": "operation_mapping.json (48 patterns)",
            "phase": "Support (Precision improvement 100%)",
        },
        "verify_operation_classification.py": {
            "purpose": "Validate classify_operation_type accuracy",
            "input": "memory/experience_db.jsonl + operation_mapping.json",
            "output": "Accuracy report (should be 100%)",
            "phase": "Testing/Validation",
        },
        "monitor_escalations.py": {
            "purpose": "Watch escalations.log, send desktop notifications",
            "input": "reports/nostall_os/loopheal/escalations.log",
            "output": "Desktop notifications (new ESCALATE event)",
            "phase": "Monitoring (Human intervention awareness)",
        },
        "analyze_growth.py": {
            "purpose": "Measure improvement: before/after code_fix timeout tuning",
            "input": "pipeline_metrics.jsonl + params_history.json",
            "output": "Growth analysis report + operation-specific breakdown",
            "phase": "Week 2 validation (Hypothesis testing)",
        },
    }

    for filename, info in descriptions.items():
        print(f"📄 {filename}")
        print(f"   Purpose: {info['purpose']}")
        print(f"   Input:   {info['input']}")
        print(f"   Output:  {info['output']}")
        print(f"   Phase:   {info['phase']}")
        print()


# ============================================================================
# Improvement Opportunities
# ============================================================================

def identify_opportunities():
    """Identify Phase 3+ opportunities"""
    print("IMPROVEMENT OPPORTUNITIES (Phase 3+)")
    print("-" * 100)
    print()

    opportunities = """
    🎯 SHORT TERM (Week 2-3):
    1. Validate operation classification in production (verify 100% accuracy holds)
    2. Measure code_fix timeout improvement (target: +4%)
    3. Apply same pattern to other operations:
       - edit: parameter tuning (batch_size, retry logic)
       - summarize: timeout adjustment (lower than code_fix)
       - code_generate: retry strategy (higher retry_max)

    🎯 MEDIUM TERM (Month 2):
    1. Extend learned mapping to other classification tasks
       - Error categorization
       - User intent detection
       - Operation severity ranking
    2. Implement multi-operation tuning simultaneously
    3. Build operation-specific thresholds (not universal)
    4. Add operation-specific escalation criteria

    🎯 LONG TERM (Month 3+):
    1. Generalize "learned mapping pattern" as reusable component
    2. Apply to other LLM systems (not just NoStall)
    3. Publish as pattern: "Observed Pattern Learning (OPL)"
    4. Build dashboard: Operation × Parameter × Improvement correlation
    5. Auto-discovery of optimal parameters per operation

    🔍 RESEARCH:
    1. Why code_fix has 78.6% of tasks? (distribution bias)
    2. Correlation between operation type and failure mode
    3. Generalization: Does learned mapping work for new operations?
    4. Cost-benefit: When is LLM fallback vs mapping better?
    """
    print(opportunities)
    print()


# ============================================================================
# Main
# ============================================================================

def main():
    generate_report()
    analyze_dataflow()
    describe_key_files()
    identify_opportunities()

    print("=" * 100)
    print("ANALYSIS COMPLETE")
    print("=" * 100)
    print()
    print("Next steps:")
    print("  1. Week 2 (2026-05-17): Run analyze_growth.py to validate hypothesis")
    print("  2. Review this analysis + results to plan Phase 3")
    print()


if __name__ == "__main__":
    main()
