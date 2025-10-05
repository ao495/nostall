#!/usr/bin/env python3
"""
utils/summary_utils.py

A module for summarization and aggregation utilities for benchmark results.
"""

import pandas as pd
from typing import Dict


def summarize_with_clean_flag(df: pd.DataFrame, mode: str, recovery_stats: Dict) -> Dict:
    """Aggregates results for a given mode from a detailed DataFrame.

    Args:
        df: DataFrame with per-record results for a single mode.
        mode: The name of the compression mode being summarized.
        recovery_stats: A dict with recovery metrics (attempts, successes).

    Returns:
        A dictionary containing the summarized statistics for the mode.
    """
    total = len(df)
    if total == 0:
        return {
            "mode": mode,
            "total": 0,
            "success_rate": 0.0,
            "failure_rate": 0.0,
            "return_rate": 0.0,
            "avg_compression": 0.0,
            "throughput_rps": 0.0,
            "recovery_attempts": 0,
            "recovery_successes": 0,
            "recovery_success_rate": 0.0,
        }

    success_count = df["success"].sum()
    return_count = df["tags"].apply(lambda tags: "return" in tags).sum()
    avg_compression = df["rate"].mean()
    total_elapsed_s = df["elapsed_ms"].sum() / 1000.0
    throughput = total / total_elapsed_s if total_elapsed_s > 0 else 0.0

    recovery_attempts = recovery_stats.get("attempts", 0)
    recovery_successes = recovery_stats.get("successes", 0)
    recovery_success_rate = (recovery_successes / recovery_attempts) if recovery_attempts > 0 else 0.0

    return {
        "mode": mode,
        "total": int(total),
        "success_rate": success_count / total,
        "failure_rate": (total - success_count) / total,
        "return_rate": return_count / total,
        "avg_compression": avg_compression,
        "throughput_rps": throughput,
        "recovery_attempts": int(recovery_attempts),
        "recovery_successes": int(recovery_successes),
        "recovery_success_rate": recovery_success_rate,
    }

def summarize_ai_stats(df: pd.DataFrame, mode: str) -> Dict:
    """Produces per-mode AI completion statistics.

    Args:
        df: DataFrame with per-record results for a single mode.
            Expected columns: 'needs_ai', 'ai_fixed', 'ai_failed'.
        mode: The name of the compression mode.

    Returns:
        A dictionary with AI-related statistics.
    """
    ai_requests = df["needs_ai"].sum()
    ai_fixed = df["ai_fixed"].sum()
    ai_failed = df["ai_failed"].sum()

    ai_success_rate = (ai_fixed / ai_requests) if ai_requests > 0 else 0.0

    return {
        "mode": mode,
        "ai_requests": int(ai_requests),
        "ai_fixed": int(ai_fixed),
        "ai_failed": int(ai_failed),
        "ai_success_rate": ai_success_rate * 100.0, # as percentage
    }
