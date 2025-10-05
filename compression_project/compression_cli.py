#!/usr/bin/env python3
"""
compression_cli.py

Unified command line interface for the compression_project.

This script consolidates multiple compression modes behind a single
entry point.  Only ``extreme``, ``hybrid``, and ``hybrid_v2`` modes are exposed by
default; the ``standard`` and ``auto`` modes are reserved for
development and are available only when the environment variable
``DEV_MODE`` is set to ``1``.  Users may select a mode explicitly via
the ``--mode`` command line option or, if omitted, by specifying a
default in a JSON configuration file.  If no mode is specified
anywhere, the script defaults to ``hybrid``.

Each mode implements a ``run_<mode>`` function in the ``modes``
package that takes a single string and returns a dictionary with the
following keys:

    ``success`` (bool): Whether the compression was considered
        successful.
    ``compressed`` (str): The resulting compressed text or an empty
        string on failure.
    ``rate`` (float): The compression ratio (output length divided by
        input length).  For modes that skip processing the original
        data (e.g. when pre‑classified as numeric or symbols), the
        ratio may be set to 1.0.
    ``tags`` (list[str]): A list of strings describing noteworthy
        events during processing (e.g. ``"error"``, ``"return"``,
        ``"failed"``, ``"skip"``, ``"fallback"``).

The CLI reads input from a text file and processes each line using
the selected mode.  It emits one JSON record per input line to
standard output, where each record is encoded as a single JSON object
containing the keys ``success``, ``compressed``, ``rate`` and
``tags``.  Logging and summarisation are handled separately.

Usage examples::

    # compress lines using the extreme mode
    python3 compression_cli.py --mode extreme --input samples.txt

    # compress using the hybrid mode
    python3 compression_cli.py --mode hybrid --input samples.txt

    # compress using the hybrid_v2 mode
    python3 compression_cli.py --mode hybrid_v2 --input samples.txt

    # use developer mode to access the standard mode
    DEV_MODE=1 python3 compression_cli.py --mode standard --input samples.txt

If ``--mode`` is not supplied, the CLI consults a ``config.json`` file
containing a ``default_mode`` key.  If the configuration is absent,
``hybrid`` is used as the fallback.

"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Callable, Dict, List
import os

# Import mode implementations.  These imports will raise ImportError
# if the corresponding module is missing, signalling to the user that
# the project is not correctly configured.
try:
    from modes.standard import run_standard  # type: ignore
    from modes.extreme import run_extreme  # type: ignore
    from modes.auto import run_auto  # type: ignore
    from modes.hybrid import run_hybrid  # type: ignore
    from modes.hybrid_v2 import run_hybrid_v2  # type: ignore
except ImportError as e:
    # Provide a clear error if the modes package is not available.
    raise SystemExit(f"Failed to import compression modes: {e}")

# Optional: import log_manager.  If it does not exist or fails to
# import, we silently ignore it.  Logging can be enabled later.
try:
    import log_manager  # type: ignore
except Exception:
    log_manager = None  # type: ignore


LOGS_DISABLED = os.environ.get('DISABLE_COMPRESSION_LOGS') == '1'

MODE_FUNCTIONS: Dict[str, Callable[[str], Dict[str, object]]] = {
    "standard": run_standard,
    "extreme": run_extreme,
    "auto": run_auto,
    "hybrid": run_hybrid,
    "hybrid_v2": run_hybrid_v2,
}


def _normalize_tags(tags) -> List[str]:
    seen = set()
    normalized: List[str] = []
    for tag in (tags or []):
        value = str(tag)
        if value not in seen:
            normalized.append(value)
            seen.add(value)
    return normalized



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


def _rate_value(result: Dict[str, object]) -> float:
    try:
        rate = result.get("rate", 1.0)
        return float(rate if rate is not None else 1.0)
    except (TypeError, ValueError):
        return 1.0


def _force_recovery(original: str, result: Dict[str, object], run_func: Callable[[str], Dict[str, object]]) -> Dict[str, object]:
    rate = _rate_value(result)
    base_tags = _normalize_tags(result.get("tags", []))
    if rate >= 1.0:
        if run_func is not run_standard:
            standard_result = run_standard(original)
            if _rate_value(standard_result) < 1.0:
                recovered = dict(standard_result)
                tags_from_standard = list(standard_result.get("tags", []) or [])
                recovered_tags = _normalize_tags(tags_from_standard + base_tags + ["recovery"])
                recovered["tags"] = recovered_tags
                return recovered
        recovered = dict(result)
        recovered["compressed"] = original
        recovered["rate"] = 1.0
        recovered["success"] = False
        recovered["tags"] = _normalize_tags(base_tags + ["return", "recovery"])
        return recovered
    if rate >= 0.95:
        if run_func is not run_standard:
            standard_result = run_standard(original)
            standard_rate = _rate_value(standard_result)
            if standard_rate < rate and standard_rate < 1.0:
                adjusted = dict(standard_result)
                tags_from_standard = list(standard_result.get("tags", []) or [])
                reasons = _attention_reasons(original, str(adjusted.get("compressed", "")))
                adjusted_tags = _normalize_tags(tags_from_standard + base_tags + ["attention"] + reasons)
                adjusted["tags"] = adjusted_tags
                return adjusted
        attention_result = dict(result)
        reasons = _attention_reasons(original, str(attention_result.get("compressed", "")))
        attention_result["tags"] = _normalize_tags(base_tags + ["attention"] + reasons)
        return attention_result
    return result


def load_default_mode(config_path: Path, fallback: str = "hybrid") -> str:
    """Load the default mode from a JSON configuration file.

    Parameters
    ----------
    config_path: Path
        Path to the configuration JSON file.
    fallback: str, optional
        Fallback mode to use if the file is missing or invalid.

    Returns
    -------
    str
        The default mode specified in the configuration file or the
        fallback if unspecified.
    """
    try:
        with config_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        mode = str(data.get("default_mode", fallback)).lower()
        return mode
    except Exception:
        return fallback


def determine_mode(args_mode: str | None, config_path: Path, supported: List[str], fallback: str = "hybrid") -> str:
    """Determine which mode to use based on command line and config.

    Precedence:
      1. If ``args_mode`` is provided, use it.
      2. Otherwise, read ``default_mode`` from the configuration file.
      3. If the config is missing or invalid, fallback to ``fallback``.

    If the resulting mode is not in ``supported``, a SystemExit is
    raised with a helpful error message.
    """
    mode = None
    if args_mode:
        mode = args_mode.lower()
    else:
        mode = load_default_mode(config_path, fallback)
    if mode not in supported:
        valid_list = ", ".join(supported)
        raise SystemExit(
            f"Invalid mode '{mode}'. Supported modes: {valid_list}."
        )
    return mode


def process_lines(
    lines: List[str],
    run_func: Callable[[str], Dict[str, object]],
    json_output: bool = True,
) -> List[Dict[str, object]]:
    """Process each line with the given run function and emit results.

    Parameters
    ----------
    lines : List[str]
        Input records to process.
    run_func : Callable[[str], Dict[str, object]]
        Mode function that returns a dict with ``success``,
        ``compressed``, ``rate`` and ``tags`` keys.
    json_output : bool, optional
        If True, the result dictionaries are serialised to JSON and
        printed to standard output (one JSON object per line).  If
        False, nothing is printed.  The list of result dictionaries
        is always returned.
    """
    import json
    results: List[Dict[str, object]] = []
    for line in lines:
        original = line.rstrip("\n")
        result = run_func(original)
        result = _force_recovery(original, result, run_func)
        results.append(result)
        if json_output:
            # Serialize result to JSON
            try:
                json_str = json.dumps(result, ensure_ascii=False)
            except Exception:
                # Fallback: convert unserialisable types to string
                serialisable = {
                    "success": bool(result.get("success")),
                    "compressed": str(result.get("compressed", "")),
                    "rate": float(result.get("rate", 0.0)),
                    "tags": [str(t) for t in result.get("tags", [])],
                }
                json_str = json.dumps(serialisable, ensure_ascii=False)
            print(json_str)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compression CLI (public modes: extreme, hybrid, hybrid_v2)."
    )
    # Determine supported modes based on DEV_MODE environment variable
    dev_mode = os.environ.get("DEV_MODE") == "1"
    supported_modes = ["extreme", "hybrid", "hybrid_v2"] + (["standard", "auto"] if dev_mode else [])
    parser.add_argument(
        "--mode",
        choices=supported_modes,
        help=(
            "Compression mode to use. Overrides the default_mode in config.json. "
            "If omitted, the default_mode from the config file will be used, or"
            " 'hybrid' if not configured."
        ),
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to the input text file (one record per line)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.json"),
        help="Path to configuration JSON file containing a default_mode key",
    )
    args = parser.parse_args()

    # Determine mode from args or config
    mode = determine_mode(args.mode, args.config, supported_modes, fallback="hybrid")
    run_func = MODE_FUNCTIONS[mode]

    # Read input lines
    try:
        with args.input.open("r", encoding="utf-8") as f:
            lines = f.readlines()
    except Exception as e:
        raise SystemExit(f"Failed to read input file: {e}")

    # Record start time for throughput calculation
    import time
    start_time = time.perf_counter()

    # Process lines and emit JSON (results returned for further processing)
    results = process_lines(lines, run_func, json_output=True)

    # Record end time
    end_time = time.perf_counter()
    elapsed = end_time - start_time if end_time > start_time else 0.0

    # Compute summary statistics
    total_records = len(results)
    success_count = 0
    failure_count = 0
    return_count = 0
    skip_count = 0
    ratio_sum = 0.0
    for res in results:
        ratio = 0.0
        try:
            ratio = float(res.get("rate", 0.0) or 0.0)
        except Exception:
            ratio = 0.0
        ratio_sum += ratio
        tags = [str(t) for t in res.get("tags", [])]
        if not res.get("success", False) or "error" in tags or "failed" in tags:
            failure_count += 1
        else:
            success_count += 1
        # Determine return / skip
        if "return" in tags:
            return_count += 1
        if "skip" in tags:
            skip_count += 1
    success_rate = success_count / total_records if total_records else 0.0
    failure_rate = failure_count / total_records if total_records else 0.0
    return_rate = return_count / total_records if total_records else 0.0
    avg_ratio = ratio_sum / total_records if total_records else 0.0
    throughput = (total_records / elapsed) if elapsed > 0 else 0.0

    # Prepare daily log rows for log_manager
    from datetime import datetime
    daily_rows = []  # type: List[List[object]]
    now_str = datetime.now().isoformat()
    for line, res in zip(lines, results):
        orig = line.rstrip("\n")
        comp = res.get("compressed", "")
        tags_list = [str(t) for t in res.get("tags", [])]
        tags_str = "|".join(tags_list)
        input_len = len(orig)
        try:
            output_len = len(comp)
        except Exception:
            output_len = 0
        try:
            ratio = float(res.get("rate", 0.0) or 0.0)
        except Exception:
            ratio = 0.0
        success_val = bool(res.get("success", False)) and "error" not in tags_list and "failed" not in tags_list
        # Determine error flag: 1 if error/failure, else 0
        error_flag = 1 if (not success_val) else 0
        # Category is not available in CLI; leave blank
        category = ""
        # Append row
        daily_rows.append([
            now_str,
            input_len,
            output_len,
            ratio,
            success_val,
            tags_str,
            category,
            error_flag,
        ])

    # Invoke log_manager if available
    if log_manager is not None and not LOGS_DISABLED:
        try:
            # Clean up old logs (retain 365 days)
            log_manager.cleanup_old_logs("logs", retention_days=365)
            # Save daily log for this run
            header = [
                "timestamp",
                "input_len",
                "output_len",
                "ratio",
                "success",
                "tags",
                "category",
                "error",
            ]
            log_manager.save_daily_log(mode, daily_rows, log_dir="logs", header=header)
            # Generate monthly summary
            log_manager.generate_monthly_summary(log_dir="logs")
        except Exception:
            # Swallow logging errors; they should not prevent CLI operation
            pass

    if not LOGS_DISABLED:
        # Write per-run summary CSV (one line) to logs/{mode}_YYYY-MM-DD.summary.csv
        # Summary columns: count, success rate, failure rate, return rate, average compression, throughput
        import csv

        today = datetime.now().date().isoformat()
        summary_dir = Path("logs")
        summary_dir.mkdir(parents=True, exist_ok=True)
        summary_file = summary_dir / f"{mode}_{today}.summary.csv"
        write_header = not summary_file.exists()
        with summary_file.open("a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow([
                    "??",
                    "???",
                    "???",
                    "???",
                    "?????",
                    "??????",
                ])
            writer.writerow([
                total_records,
                f"{success_rate*100:.2f}%",
                f"{failure_rate*100:.2f}%",
                f"{return_rate*100:.2f}%",
                f"{avg_ratio:.4f}",
                f"{throughput:.2f}",
            ])



if __name__ == "__main__":
    main()











