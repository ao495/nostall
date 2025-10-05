"""
FastAPI server exposing compression functionality with API key authentication.

This module implements two endpoints:

* ``GET /health`` – Returns a simple status response.
* ``POST /compress`` – Accepts a JSON payload with a ``text`` field and an
  optional ``mode`` field (``extreme`` or ``hybrid``).  It returns the
  compression result along with metadata.  Authentication via the
  ``x-api-key`` header is required.

The server reads configuration values from ``config.json``.  The following
settings are recognised and may be overridden by environment variables:

* ``default_mode`` – Default compression mode when none is supplied.  Can
  be overridden via ``DEFAULT_MODE``.
* ``api_keys`` – List of valid API keys.  Can be overridden via
  ``API_KEYS``, a comma‑separated string.
* ``rate_limit_per_min`` – Maximum requests per minute per API key.
  Override with ``RATE_LIMIT_PER_MIN``.
* ``max_text_chars`` – Maximum allowed input text length.
  Override with ``MAX_TEXT_CHARS``.
* ``log_retention_days`` – Number of days to retain log files.
  Override with ``LOG_RETENTION_DAYS``.

All requests are subject to a simple sliding window rate limiter.  If
the rate limit is exceeded, a 429 response is returned.  If the input
text length exceeds ``max_text_chars``, a 413 response is returned.

Logging: Each call to ``/compress`` writes a row to the daily log via
``log_manager.save_daily_log`` and triggers generation of the monthly
summary.  Old logs are cleaned up on startup using
``log_manager.cleanup_old_logs``.
"""

from __future__ import annotations

import os
import json
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

# Import mode functions from the modes package
try:
    from modes.extreme import run_extreme  # type: ignore
    from modes.hybrid import run_hybrid  # type: ignore
    from modes.standard import run_standard  # type: ignore
except ImportError as e:
    raise SystemExit(f"Failed to import compression modes: {e}")

# Import log manager if available
try:
    import log_manager  # type: ignore
except Exception:
    log_manager = None  # type: ignore


class CompressRequest(BaseModel):
    text: str = Field(..., description="Input text to compress")
    mode: Optional[str] = Field(None, description="Compression mode: extreme or hybrid")


class CompressResponse(BaseModel):
    success: bool
    mode: str
    rate: float
    compressed: str
    tags: List[str]
    input_len: int
    output_len: int
    ts: str


def _merge_tags(*groups) -> List[str]:
    merged: List[str] = []
    seen = set()
    for group in groups:
        if not group:
            continue
        for tag in group:
            value = str(tag)
            if value not in seen:
                seen.add(value)
                merged.append(value)
    return merged



_PAIR_CHAR_GROUPS = [
    ("(", ")"),
    ("[", "]"),
    ("{", "}"),
    ("<", ">"),
    ("（", "）"),
    ("［", "］"),
    ("｛", "｝"),
    ("＜", "＞"),
    ("「", "」"),
    ("『", "』"),
    ("《", "》"),
    ("〈", "〉"),
]
_SYMMETRIC_QUOTES = ['"', "'"]
_CONJUNCTIONS_ALPHA = {
    "and",
    "or",
    "but",
    "so",
    "yet",
    "nor",
    "because",
    "however",
    "therefore",
    "moreover",
    "furthermore",
    "meanwhile",
    "nevertheless",
    "otherwise",
    "though",
    "although",
    "whereas",
    "while",
}
_CONJUNCTIONS_NONALPHA = [
    "そして",
    "しかし",
    "ですが",
    "だが",
    "だけど",
    "さらに",
    "また",
    "しかしながら",
    "なので",
    "だから",
    "ゆえに",
    "それから",
]
_NUMERIC_UNIT_PATTERN = re.compile(r"(\d+(?:[.,]\d+)?)(?:\s*)([A-Za-z°℃℉%‰µμ/]+)")


def _has_unbalanced_pairs(original: str, candidate: str) -> bool:
    for open_char, close_char in _PAIR_CHAR_GROUPS:
        orig_open = original.count(open_char)
        orig_close = original.count(close_char)
        cand_open = candidate.count(open_char)
        cand_close = candidate.count(close_char)
        if orig_open or orig_close:
            if orig_open != cand_open or orig_close != cand_close:
                return True
    for char in _SYMMETRIC_QUOTES:
        orig_count = original.count(char)
        if not orig_count:
            continue
        if candidate.count(char) != orig_count:
            return True
    return False


def _has_conjunction_gap(original: str, candidate: str) -> bool:
    for conj in _CONJUNCTIONS_ALPHA:
        pattern = rf"(?i){re.escape(conj)}"
        if re.search(pattern, original) and not re.search(pattern, candidate):
            return True
    for conj in _CONJUNCTIONS_NONALPHA:
        if conj in original and conj not in candidate:
            return True
    return False


def _extract_unit_signatures(text: str) -> List[str]:
    signatures: List[str] = []
    for match in _NUMERIC_UNIT_PATTERN.finditer(text):
        number = match.group(1).replace(',', '').replace(' ', '')
        unit = match.group(2)
        if not unit:
            continue
        signatures.append(f"{number}{unit}".lower())
    return signatures


def _has_unit_loss(original: str, candidate: str) -> bool:
    signatures = _extract_unit_signatures(original)
    if not signatures:
        return False
    compact_candidate = re.sub(r"\s+", "", candidate.lower())
    for signature in signatures:
        if signature not in compact_candidate:
            return True
    return False


def _attention_reasons(original: str, candidate: str) -> List[str]:
    reasons: List[str] = []
    if _has_unbalanced_pairs(original, candidate):
        reasons.append("attention_pairs")
    if _has_conjunction_gap(original, candidate):
        reasons.append("attention_conjunction")
    if _has_unit_loss(original, candidate):
        reasons.append("attention_units")
    return reasons


def _rate_value(result: Dict[str, Any]) -> float:
    try:
        rate = result.get("rate", 1.0)
        return float(rate if rate is not None else 1.0)
    except (TypeError, ValueError):
        return 1.0


def _force_recovery(original: str, result: Dict[str, Any], fallback_mode=None) -> Dict[str, Any]:
    rate = _rate_value(result)
    base_tags = [str(t) for t in result.get("tags", [])]
    if rate >= 1.0:
        if fallback_mode is not None:
            standard_result = fallback_mode(original)
            if _rate_value(standard_result) < 1.0:
                recovered = dict(standard_result)
                recovered["tags"] = _merge_tags(standard_result.get("tags", []), base_tags, ["recovery"])
                return recovered
        recovered = dict(result)
        recovered["compressed"] = original
        recovered["rate"] = 1.0
        recovered["success"] = False
        recovered["tags"] = _merge_tags(base_tags, ["return", "recovery"])
        return recovered
    if rate >= 0.95:
        if fallback_mode is not None:
            standard_result = fallback_mode(original)
            standard_rate = _rate_value(standard_result)
            if standard_rate < rate and standard_rate < 1.0:
                adjusted = dict(standard_result)
                reasons = _attention_reasons(original, str(adjusted.get("compressed", "")))
                adjusted["tags"] = _merge_tags(standard_result.get("tags", []), base_tags, ["attention"], reasons)
                return adjusted
        attention_result = dict(result)
        reasons = _attention_reasons(original, str(attention_result.get("compressed", "")))
        attention_result["tags"] = _merge_tags(base_tags, ["attention"], reasons)
        return attention_result
    return result


def load_config(path: str) -> Dict[str, Any]:
    """Load configuration from JSON file and apply environment overrides."""
    # Default config
    cfg: Dict[str, Any] = {
        "default_mode": "hybrid",
        "api_keys": ["testkey123"],
        "rate_limit_per_min": 60,
        "max_text_chars": 2000,
        "log_retention_days": 365,
    }
    # Read file
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Merge keys
        cfg.update({k: data[k] for k in data if k in cfg})
    except Exception:
        # Use defaults silently if file missing or invalid
        pass
    # Environment overrides
    api_keys_env = os.environ.get("API_KEYS")
    if api_keys_env:
        cfg["api_keys"] = [k.strip() for k in api_keys_env.split(",") if k.strip()]
    default_mode_env = os.environ.get("DEFAULT_MODE")
    if default_mode_env:
        cfg["default_mode"] = default_mode_env.lower()
    rate_limit_env = os.environ.get("RATE_LIMIT_PER_MIN")
    if rate_limit_env:
        try:
            cfg["rate_limit_per_min"] = int(rate_limit_env)
        except ValueError:
            pass
    max_text_env = os.environ.get("MAX_TEXT_CHARS")
    if max_text_env:
        try:
            cfg["max_text_chars"] = int(max_text_env)
        except ValueError:
            pass
    retention_env = os.environ.get("LOG_RETENTION_DAYS")
    if retention_env:
        try:
            cfg["log_retention_days"] = int(retention_env)
        except ValueError:
            pass
    return cfg


app = FastAPI()

# Load configuration
CONFIG_PATH = os.environ.get("CONFIG_PATH", "config.json")
PRESETS_PATH = "config.presets.json"  # not used here but reserved
config = load_config(CONFIG_PATH)

# Rate limiter state: maps api_key -> (count, window_start_timestamp)
rate_state: Dict[str, Dict[str, Any]] = {}


def check_rate_limit(api_key: str) -> None:
    """Check and update the rate limit for the given API key.

    Raises HTTPException with status 429 if the key has exceeded its quota.
    """
    limit = config.get("rate_limit_per_min", 60)
    now = time.time()
    window = int(now // 60)  # minute granularity
    info = rate_state.get(api_key)
    if info and info.get("window") == window:
        if info.get("count", 0) >= limit:
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        else:
            info["count"] += 1
    else:
        # New window
        rate_state[api_key] = {"window": window, "count": 1}


@app.on_event("startup")
async def startup_event() -> None:
    """Perform startup tasks such as log cleanup."""
    if log_manager is not None:
        try:
            # Remove old logs
            retention = config.get("log_retention_days", 365)
            log_manager.cleanup_old_logs("logs", retention_days=retention)
        except Exception:
            pass


@app.get("/health")
async def health() -> Dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/compress")
async def compress(
    request: Request,
    payload: CompressRequest,
    x_api_key: str = Header(..., alias="x-api-key"),
) -> CompressResponse:
    """Compress a given text using the specified mode.

    The API key is required via the ``x-api-key`` header.  Only
    ``extreme`` and ``hybrid`` modes are permitted.  If no mode is
    provided, the server's default mode is used.
    """
    # Authenticate
    if x_api_key not in config.get("api_keys", []):
        raise HTTPException(status_code=401, detail="Invalid API key")
    # Rate limit
    check_rate_limit(x_api_key)
    text = payload.text or ""
    mode = (payload.mode or config.get("default_mode", "hybrid")).lower()
    allowed_modes = {"extreme": run_extreme, "hybrid": run_hybrid}
    if mode not in allowed_modes:
        raise HTTPException(status_code=400, detail="Unsupported mode")
    # Check text length
    max_chars = config.get("max_text_chars", 2000)
    if len(text) > max_chars:
        raise HTTPException(status_code=413, detail="Payload too large")
    start = time.perf_counter()
    # Run compression
    res = allowed_modes[mode](text)
    res = _force_recovery(text, res, fallback_mode=run_standard)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    # Prepare response fields
    success = bool(res.get("success", False))
    comp = str(res.get("compressed", ""))
    try:
        rate = float(res.get("rate", 0.0) or 0.0)
    except Exception:
        rate = 0.0
    tags = [str(t) for t in res.get("tags", [])]
    input_len = len(text)
    output_len = len(comp)
    ts = datetime.utcnow().isoformat()
    # Log entry via log_manager
    if log_manager is not None:
        try:
            header = [
                "timestamp",
                "mode",
                "input_len",
                "output_len",
                "rate",
                "success",
                "tags",
                "category",
                "error",
                "elapsed_ms",
            ]
            row = [
                ts,
                mode,
                input_len,
                output_len,
                rate,
                success,
                "|".join(tags),
                "",
                1 if not success else 0,
                round(elapsed_ms, 3),
            ]
            log_manager.save_daily_log(mode, [row], log_dir="logs", header=header)
            log_manager.generate_monthly_summary(log_dir="logs")
        except Exception:
            pass
    # Return response
    return CompressResponse(
        success=success,
        mode=mode,
        rate=rate,
        compressed=comp,
        tags=tags,
        input_len=input_len,
        output_len=output_len,
        ts=ts,
    )

