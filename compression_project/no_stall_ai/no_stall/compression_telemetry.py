"""Utilities for recording compression telemetry for NoStall."""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

__all__ = ["log_compression_run"]

TELEMETRY_DIR = Path(os.environ.get("COMPRESSION_TELEMETRY_DIR", "media/telemetry"))
TELEMETRY_FILE = os.environ.get("COMPRESSION_TELEMETRY_FILE", "compression_runs.jsonl")
TELEMETRY_PATH = TELEMETRY_DIR / TELEMETRY_FILE


def log_compression_run(
    *,
    source: str,
    input_tokens: int,
    output_tokens: int,
    compression_mode: str,
    elapsed_ms: Optional[int] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Append a single compression run entry to the telemetry log.

    Parameters
    ----------
    source : str
        Origin of the compression measurement (e.g., module name).
    input_tokens : int
        Token count before compression.
    output_tokens : int
        Token count after compression.
    compression_mode : str
        Label that describes the compression mode being measured.
    elapsed_ms : Optional[int]
        Duration of the compression step (milliseconds). Omitted if unknown.
    extra : Optional[Dict[str, Any]]
        Additional fields to surface for later analysis.
    """
    TELEMETRY_DIR.mkdir(parents=True, exist_ok=True)

    reduction_ratio = 0.0
    if input_tokens > 0:
        reduction_ratio = 1.0 - (output_tokens / input_tokens)

    entry: Dict[str, Any] = {
        "ts": datetime.utcnow().isoformat() + "Z",
        "source": source,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "reduction_ratio": round(reduction_ratio, 4),
        "compression_mode": compression_mode,
    }

    if elapsed_ms is not None:
        entry["elapsed_ms"] = elapsed_ms

    if extra:
        entry["extra"] = extra

    with TELEMETRY_PATH.open("a", encoding="utf-8") as fh:
        json.dump(entry, fh, ensure_ascii=False)
        fh.write("\n")
