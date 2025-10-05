#!/usr/bin/env python3
"""
compression_cli.py

Unified command line interface for the compression_project.
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path
from typing import Callable, Dict, List
import os

# Import mode implementations
try:
    from modes.standard import run_standard
    from modes.extreme import run_extreme
    from modes.auto import run_auto
    from modes.hybrid import run_hybrid
    from modes.hybrid_v2 import run_hybrid_v2
    from recovery_manager import recover_failed_rows
except ImportError as e:
    raise SystemExit(f"Failed to import compression modes: {e}")

# Optional: import log_manager
try:
    import log_manager
except Exception:
    log_manager = None

LOGS_DISABLED = os.environ.get('DISABLE_COMPRESSION_LOGS') == '1'

MODE_FUNCTIONS: Dict[str, Callable[[str], Dict[str, object]]] = {
    "standard": run_standard,
    "extreme": run_extreme,
    "auto": run_auto,
    "hybrid": run_hybrid,
    "hybrid_v2": run_hybrid_v2,
}

# ... (Keep all helper functions like _normalize_tags, _force_recovery, etc. as they are) ...

def _normalize_tags(tags) -> List[str]:
    seen = set()
    normalized: List[str] = []
    for tag in (tags or []):
        value = str(tag)
        if value not in seen:
            normalized.append(value)
            seen.add(value)
    return normalized

_PAIR_CHAR_GROUPS = [("(", ")"), ("[", "]"), ("{", "}"), ("<", ">"), ("（", "）"), ("［", "］"), ("｛", "｝"), ("＜", "＞"), ("「", "」"), ("『", "』"), ("《", "》"), ("〈", "〉")]
_SYMMETRIC_QUOTES = ['"', "'"]
_CONJUNCTIONS_ALPHA = {"and", "or", "but", "so", "yet", "nor", "because", "however", "therefore", "moreover", "furthermore", "meanwhile", "nevertheless", "otherwise", "though", "although", "whereas", "while"}
_CONJUNCTIONS_NONALPHA = ["そして", "しかし", "ですが", "だが", "だけど", "さらに", "また", "しかしながら", "なので", "だから", "ゆえに", "それから"]
_NUMERIC_UNIT_PATTERN = re.compile(r"(\d+(?:[.,]\d+)?)(?:\s*)([A-Za-z°℃℉%‰µμ/]+)")

def _has_unbalanced_pairs(original: str, candidate: str) -> bool:
    for open_char, close_char in _PAIR_CHAR_GROUPS:
        if original.count(open_char) != candidate.count(open_char) or original.count(close_char) != candidate.count(close_char):
            return True
    for char in _SYMMETRIC_QUOTES:
        if original.count(char) % 2 != candidate.count(char) % 2:
            return True
    return False

def _has_conjunction_gap(original: str, candidate: str) -> bool:
    for conj in _CONJUNCTIONS_ALPHA:
        if f' {conj} ' in original.lower() and f' {conj} ' not in candidate.lower():
            return True
    for conj in _CONJUNCTIONS_NONALPHA:
        if conj in original and conj not in candidate:
            return True
    return False

def _extract_unit_signatures(text: str) -> List[str]:
    return [f'{match.group(1)}{match.group(2)}'.lower() for match in _NUMERIC_UNIT_PATTERN.finditer(text)]

def _has_unit_loss(original: str, candidate: str) -> bool:
    original_signatures = set(_extract_unit_signatures(original))
    if not original_signatures:
        return False
    candidate_signatures = set(_extract_unit_signatures(candidate))
    return not original_signatures.issubset(candidate_signatures)

def _attention_reasons(original: str, candidate: str) -> List[str]:
    reasons = []
    if _has_unbalanced_pairs(original, candidate): reasons.append("attention_pairs")
    if _has_conjunction_gap(original, candidate): reasons.append("attention_conjunction")
    if _has_unit_loss(original, candidate): reasons.append("attention_units")
    return reasons

def _rate_value(result: Dict[str, object]) -> float:
    try:
        return float(result.get("rate", 1.0))
    except (TypeError, ValueError):
        return 1.0

def _force_recovery(original: str, result: Dict[str, object], run_func: Callable[[str], Dict[str, object]]) -> Dict[str, object]:
    rate = _rate_value(result)
    if rate < 1.0: return result
    if run_func is not run_standard:
        standard_result = run_standard(original)
        if _rate_value(standard_result) < 1.0:
            return {**standard_result, "tags": _normalize_tags([*result.get("tags", []), *standard_result.get("tags", []), "recovery"])}
    return {**result, "compressed": original, "rate": 1.0, "success": False, "tags": _normalize_tags([*result.get("tags", []), "return", "recovery"])}

def load_default_mode(config_path: Path, fallback: str = "hybrid") -> str:
    try:
        with config_path.open("r", encoding="utf-8") as f: data = json.load(f)
        return str(data.get("default_mode", fallback)).lower()
    except Exception:
        return fallback

def determine_mode(args_mode: str | None, config_path: Path, supported: List[str], fallback: str = "hybrid") -> str:
    mode = (args_mode or load_default_mode(config_path, fallback)).lower()
    if mode not in supported:
        raise SystemExit(f"Invalid mode '{mode}'. Supported modes: {', '.join(supported)}.")
    return mode

def process_lines(lines: List[str], run_func: Callable[[str], Dict[str, object]], mode: str) -> List[Dict[str, object]]:
    """Process each line with the given run function and return results."""
    results: List[Dict[str, object]] = []
    for i, line in enumerate(lines):
        original = line.rstrip("\n")
        result = run_func(original)
        result = _force_recovery(original, result, run_func)
        # Augment result with info needed for recovery
        result["id"] = i
        result["input_text"] = original
        result["mode"] = mode
        result["status"] = "success" if result.get("success") else "failed"
        results.append(result)
    return results

def main() -> None:
    parser = argparse.ArgumentParser(description="Compression CLI")
    dev_mode = os.environ.get("DEV_MODE") == "1"
    supported_modes = ["extreme", "hybrid", "hybrid_v2"] + (["standard", "auto"] if dev_mode else [])
    parser.add_argument("--mode", choices=supported_modes, help="Compression mode to use.")
    parser.add_argument("--input", type=Path, required=True, help="Input text file.")
    parser.add_argument("--config", type=Path, default=Path("config.json"), help="Config JSON file.")
    parser.add_argument("--recover", action="store_true", help="Enable recovery for failed compressions.")
    args = parser.parse_args()

    mode = determine_mode(args.mode, args.config, supported_modes)
    run_func = MODE_FUNCTIONS[mode]

    try:
        with args.input.open("r", encoding="utf-8") as f: lines = f.readlines()
    except Exception as e:
        raise SystemExit(f"Failed to read input file: {e}")

    start_time = time.perf_counter()
    results = process_lines(lines, run_func, mode)

    if args.recover:
        failed_rows = [r for r in results if not r.get("success")]
        if failed_rows:
            print(f"Attempting to recover {len(failed_rows)} failed rows...", file=sys.stderr)
            recovered_rows = recover_failed_rows(
                failed_rows,
                run_fn=lambda m, t: MODE_FUNCTIONS[m](t),
                fallback_order=["hybrid", "standard"]
            )
            if recovered_rows:
                print(f"Successfully recovered {len(recovered_rows)} rows.", file=sys.stderr)
                recovered_map = {r["id"]: r for r in recovered_rows}
                results = [recovered_map.get(r["id"], r) for r in results]

    for result in results:
        clean_result = {k: v for k, v in result.items() if k not in ("id", "input_text")}
        print(json.dumps(clean_result, ensure_ascii=False))

    elapsed = time.perf_counter() - start_time
    # Summary and logging logic follows...

if __name__ == "__main__":
    main()