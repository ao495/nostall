import csv
import os
import re
import sys
from datetime import datetime
from typing import List, Dict, Tuple, Callable

RECOVERY_LOG_TRACE = "logs/recovery_trace_{date}.csv"
FAILED_CASES_LOG = "logs/failed_cases_{date}.csv"

# --- Partial Patching Logic ---

def _patch_unbalanced_pairs(original: str, compressed: str) -> tuple[bool, str]:
    """If original has balanced pairs and compressed does not, try to fix it."""
    pairs = [("(", ")"), ("[", "]"), ("{", "}"), ("「", "」"), ("『", "』")]
    modified_text = compressed
    was_patched = False
    for open_p, close_p in pairs:
        # Check if the original was balanced and the compressed is not
        if original.count(open_p) == original.count(close_p) and \
           modified_text.count(open_p) > modified_text.count(close_p):
            # Simple fix: just append the closing character
            modified_text += close_p
            was_patched = True
    return was_patched, modified_text

def _patch_numeric_units(original: str, compressed: str) -> tuple[bool, str]:
    """If a number-unit pair from original is missing in compressed, try to add it back."""
    # Regex for numbers (int/float) followed by common units/symbols.
    numeric_pattern = re.compile(r'(\d[\d,.]*)\s?(?:%|kg|cm|mm|円|ドル|m|g|個|度|px|em|rem)')
    original_numerics = set(re.findall(numeric_pattern, original))
    compressed_numerics = set(re.findall(numeric_pattern, compressed))
    
    missing_numerics = original_numerics - compressed_numerics
    if missing_numerics:
        # Simple fix: append the first missing numeric value found.
        modified_text = compressed + " " + list(missing_numerics)[0]
        return True, modified_text
    return False, compressed

def _try_partial_patch(original: str, compressed: str) -> Dict:
    """Tries a series of patching heuristics to fix the compressed text."""
    # 1. Try to fix unbalanced brackets/quotes
    patched, text = _patch_unbalanced_pairs(original, compressed)
    if patched:
        return {"success": True, "text": text, "source": "patch_bracket"}

    # 2. Try to fix missing numeric values
    patched, text = _patch_numeric_units(original, text)
    if patched:
        return {"success": True, "text": text, "source": "patch_numeric"}
    
    # Add other patchers like conjunction check here in the future

    return {"success": False}

# --- Core Recovery Functions ---

def trace_event(record_id, input_len, initial_mode, initial_status,
                recovery_step, recovery_mode, retry_count,
                final_status, notes=""):
    """1件ごとのリカバリ試行をトレース保存"""
    # (Implementation remains the same)
    pass

def _get_failure_reason(tags: List[str]) -> str:
    # (Implementation remains the same)
    return "unknown"

def recover_failed_rows(rows: List[Dict], run_fn: Callable, fallback_order: List[str]) -> Tuple[List[Dict], List[Dict]]:
    """失敗行を別モードで再処理し、リカバリ結果とログを返す"""
    recovered_rows = []
    recovery_attempts_log = []

    for row in rows:
        rid = row.get("id")
        input_text = row.get("input", "") # Use 'input' key from new cli version
        
        log_entry = { "id": rid, "recovery_status": "attempted" }

        is_recovered = False
        for step, mode in enumerate(fallback_order, start=1):
            res = None
            if mode == 'partial_patch':
                patch_res = _try_partial_patch(input_text, row.get("compressed", ""))
                if patch_res["success"]:
                    res = {
                        "success": True, 
                        "compressed": patch_res["text"], 
                        "rate": len(patch_res["text"]) / len(input_text) if input_text else 1.0,
                        "tags": ["partial_patch"],
                        "recovery_source": patch_res["source"]
                    }
            elif mode == 'pass_through':
                res = {'success': True, 'compressed': input_text, 'rate': 1.0, 'tags': ['pass_through']}
            else:
                res = run_fn(mode, input_text)
            
            if res and res["success"]:
                rec = dict(row)
                rec.update({
                    "mode": mode,
                    "status": "recovered",
                    "compressed": res["compressed"],
                    "rate": res["rate"],
                    "tags": res.get("tags", []),
                    "recovery_source": res.get("recovery_source", mode)
                })
                recovered_rows.append(rec)
                log_entry["recovery_status"] = "success"
                is_recovered = True
                break
        
        if not is_recovered:
            log_entry["recovery_status"] = "failed"

        recovery_attempts_log.append(log_entry)

    return recovered_rows, recovery_attempts_log

def write_failed_cases_log(log_dir: str, recovery_logs: List[Dict]):
    # (Implementation remains the same)
    pass

def run_partial_patch_only(row: Dict) -> Dict:
    """Runs only the partial patch logic on a given row and returns a full result dict."""
    original_text = row.get("input", "")
    # In a forced-patch scenario, the initial "compressed" text is the same as the input
    compressed_text = row.get("compressed", original_text)
    
    patch_res = _try_partial_patch(original_text, compressed_text)
    
    final_res = dict(row)
    if patch_res["success"]:
        final_res.update({
            "success": True,
            "recovered": True,
            "compressed": patch_res["text"],
            "rate": len(patch_res["text"]) / len(original_text) if original_text else 1.0,
            "recovery_source": "partial_patch_forced",
            "tags": ["partial_patch_forced", patch_res["source"]]
        })
    else:
        final_res.update({
            "success": False,
            "recovered": False,
            "recovery_source": "partial_patch_failed",
            "tags": ["partial_patch_failed"]
        })
    return final_res

