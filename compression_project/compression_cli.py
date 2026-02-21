#!/usr/bin/env python3
"""
compression_cli.py

Unified command line interface for the compression_project.
"""

# Imports from original cli, run_test.py, and utils/compression.py
import argparse
import json
import sys
from pathlib import Path
import csv
import string
from typing import Callable, Dict, List, Iterable, Tuple, Union
import os
import re
from collections import Counter
from datetime import datetime # Added for datetime.now()

# --- Constants ---
PUNCTUATION_EXTRA = r"。。、，．：；！？・/\-+*=~^%$#@&()[]{}<>"
_NUMBER_PATTERN = re.compile(r'-?\d+(?:\.\d+)?')

STOP_WORDS = ["そして", "しかし", "それで", "なお", "ちなみに", "また", "and", "but", "so", "or", "yet"]
REDUNDANT_PHRASES = {
    "in order to": "to",
    "at this point in time": "now",
    "due to the fact that": "because",
    "the reason why": "the reason",
    "has the ability to": "can",
    "make use of": "use",
    "in the event that": "if",
    "for the purpose of": "for",
    "at the present time": "now",
}
DECORATIVE_SYMBOLS = ["〜", "★", "◆"]
WEAK_ADVERBS = ["very", "really", "extremely"]
MEANINGLESS_ADVERBS = ["basically", "actually", "definitely", "clearly", "literally", "really", "very"]
REPETITIVE_PHRASES = {"past history": "history", "future plans": "plans", "each and every": "each", "end result": "result", "first and foremost": "first", "true facts": "facts", "free gift": "gift", "personal opinion": "opinion", "new innovation": "innovation", "completely unique": "unique", "personal friend": "friend", "safe haven": "haven"}
INTENSIFIERS = ["absolutely", "completely", "totally", "entirely", "utterly", "highly", "quite", "remarkably", "exceptionally"]
AMBIGUOUS_ADVERBS = ["really", "truly", "literally", "very", "extremely", "basically", "actually", "definitely", "clearly", "essentially", "virtually", "practically"]

# --- Globals ---

SELECTED_RULES = None  # type: set[str] | None

def rule_allowed(tag: str) -> bool:
    if SELECTED_RULES is None:
        return True
    return tag in SELECTED_RULES


# --- Utility Functions ---

def _normalize_run_tag(raw_tag: str | None) -> str:
    """Return a filesystem-friendly run tag, falling back to a timestamp."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    if not raw_tag:
        return timestamp

    sanitized = re.sub(r"[^0-9A-Za-z_-]+", "-", raw_tag.strip())
    sanitized = sanitized.strip("-_")
    return sanitized or timestamp


def prepare_output_dir(base_dir: str | Path, run_tag: str | None = None) -> Path:
    """Create a unique output directory and return its Path."""
    base_path = Path(base_dir)
    base_path.mkdir(parents=True, exist_ok=True)

    if run_tag:
        tag = _normalize_run_tag(run_tag)
    else:
        tag = _normalize_run_tag(None)

    output_path = base_path / tag
    output_path.mkdir(parents=True, exist_ok=True)

    print(f"ログ出力先: {output_path}")
    return output_path

def sub_hit(text, pattern, repl, tag, hits, flags=0):
    if not rule_allowed(tag):
        return text
    new = re.sub(pattern, repl, text, flags=flags)
    if new != text:
        hits.append({"rule": tag})
    return new

def _balance_brackets(text: str) -> str:
    """シンプルな括弧補完: '(' と ')' の数だけ見て、不足分を補う"""
    opens = text.count("(")
    closes = text.count(")")
    if opens > closes:
        text += ")" * (opens - closes)
    elif closes > opens:
        text = "(" * (closes - opens) + text
    return text

def write_rule_hits_log(rule_hits_data: List[Dict], output_base_dir: Path, mode: str) -> None:
    if not rule_hits_data:
        return

    rule_hits_log_path = output_base_dir / f"{mode}_rule_hits.csv"
    file_exists = rule_hits_log_path.exists()
    needs_header = (not file_exists) or rule_hits_log_path.stat().st_size == 0

    with rule_hits_log_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["id", "rule"])
        if needs_header:
            writer.writeheader()
        writer.writerows(rule_hits_data)

# --- Filter functions defined LOCALLY to avoid import issues ---

def filter_ai(text: str) -> dict:
    hits = [] # Initialize hits list
    processed_text = text

    # 1. 数値＋単位のスペース
    processed_text = re.sub(r"(\d+)\s*([a-zA-Z%]+)", r"\1 \2", processed_text)

    # 2. 全角英数字を半角へ (translate doesn't use sub_hit)
    if rule_allowed("full_width_to_half_width"):
        table = str.maketrans(
            "０１２３４５６７８９ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ",
            "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        )
        new_text = processed_text.translate(table)
        if new_text != processed_text:
            hits.append({"rule": "full_width_to_half_width"})
        processed_text = new_text

    # 3. 不要改行除去
    processed_text = sub_hit(processed_text, r"\s*\n\s*", " ", "remove_newlines", hits)

    # 4. 連続スペースを1つに
    processed_text = sub_hit(processed_text, r"\s{2,}", " ", "collapse_spaces", hits)

    # 5. 句読点＋スペース調整
    processed_text = sub_hit(processed_text, r"([.,!?])([^\s])", r"\1 \2", "punct_space", hits)

    # 6. 括弧ペア補正 (最後に適用)
    if rule_allowed("balance_brackets"):
        balanced_text = _balance_brackets(processed_text)
        if balanced_text != processed_text:
            hits.append({"rule": "balance_brackets"})
        processed_text = balanced_text

    # --- Top AI Rules (from ranking) ---
    # 7. 接続詞の削除 (and, but)
    for word in ["and", "but"]:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"remove_conjunction_{word}", hits, flags=re.IGNORECASE)

    # 8. 強調語の削除 (absolutely)
    processed_text = sub_hit(processed_text, r"\babsolutely\b", "", "remove_intensifier_absolutely", hits)

    # --- Removed/Commented out low-frequency rules ---
    # # 弱い形容詞/副詞の削減
    # for word in AMBIGUOUS_ADVERBS:
    #     processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"[\s.,!?;:]*", "", f"remove_ambiguous_adverb_{word}", hits)

    # # 冗長表現の短縮
    # for old, new in REDUNDANT_PHRASES.items():
    #     processed_text = sub_hit(processed_text, re.escape(old), new, f"shorten_phrase_{old}", hits)

    # # 記号の削除
    # for symbol in DECORATIVE_SYMBOLS:
    #     processed_text = sub_hit(processed_text, re.escape(symbol), "", f"remove_symbol_{symbol}", hits)

    # # 重複語の削除
    # for old, new in REPETITIVE_PHRASES.items():
    #     processed_text = sub_hit(processed_text, re.escape(old), new, f"remove_repetitive_phrase_{old}", hits)

    # # 不要な強調語の削除
    # for word in INTENSIFIERS:
    #     processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"remove_intensifier_{word}", hits)

    # 最終的なスペースの正規化とトリム
    processed_text = re.sub(r'\s+', ' ', processed_text).strip()

    return {
        "id": None, "input": text, "compressed": processed_text,
        "ratio": len(processed_text) / len(text) if text else 0, "success": True,
        "rule_hits": hits # Return hits list
    }

# Dummy functions for other modes
def filter_human(text: str) -> dict:
    hits = []
    processed_text = text

    # common のルールを適用 (空白正規化・単一改行→スペース)
    # 空白正規化 (multiple spaces to single space)
    processed_text = sub_hit(processed_text, r"\s{2,}", " ", "human_collapse_spaces", hits)

    # 単一改行 → スペース
    processed_text = sub_hit(processed_text, r"(?<!\n)\n(?!\n)", " ", "human_newline_to_space", hits)

    # 句読点＋スペース調整
    processed_text = sub_hit(processed_text, r"([.,!?])([^\s])", r"\1 \2", "human_punct_space", hits)

    # --- Top AI Rules ---
    # 接続詞の削除
    for word in STOP_WORDS:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"human_remove_conjunction_{word}", hits)

    # 冗長表現の短縮
    for old, new in REDUNDANT_PHRASES.items():
        processed_text = sub_hit(processed_text, re.escape(old), new, f"human_shorten_phrase_{old}", hits)

    # 強調語の削除
    for word in INTENSIFIERS:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"human_remove_intensifier_{word}", hits)

    # 弱い副詞の削除
    for word in WEAK_ADVERBS:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"human_remove_weak_adverb_{word}", hits)

    # 重複語の削除
    for old, new in REPETITIVE_PHRASES.items():
        processed_text = sub_hit(processed_text, re.escape(old), new, f"human_remove_repetitive_phrase_{old}", hits)

    return {"id": None, "input": text, "compressed": processed_text, "ratio": len(processed_text) / len(text) if text else 0, "success": True, "rule_hits": hits}

def filter_common(text: str) -> dict:
    hits = []
    processed_text = text

    # 1. 連続スペースを1つに (already implemented)
    processed_text = sub_hit(processed_text, r"\s{2,}", " ", "common_collapse_spaces", hits)

    # 2. 単一改行 → スペース (already implemented)
    processed_text = sub_hit(processed_text, r"(?<!\n)\n(?!\n)", " ", "common_newline_to_space", hits)

    # 3. 制御文字や不可視文字を削除 (new)
    processed_text = sub_hit(processed_text, r"[\x00-\x1f\x7f-\x9f]", "", "common_remove_control_chars", hits)

    # --- Top AI Rules ---
    # 接続詞の削除
    for word in STOP_WORDS:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"common_remove_conjunction_{word}", hits)

    # 冗長表現の短縮
    for old, new in REDUNDANT_PHRASES.items():
        processed_text = sub_hit(processed_text, re.escape(old), new, f"common_shorten_phrase_{old}", hits)

    # 強調語の削除
    for word in INTENSIFIERS:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"common_remove_intensifier_{word}", hits)

    # 弱い副詞の削除
    for word in WEAK_ADVERBS:
        processed_text = sub_hit(processed_text, r"\b" + re.escape(word) + r"\b", "", f"common_remove_weak_adverb_{word}", hits)

    # 重複語の削除
    for old, new in REPETITIVE_PHRASES.items():
        processed_text = sub_hit(processed_text, re.escape(old), new, f"common_remove_repetitive_phrase_{old}", hits)

    return {"id": None, "input": text, "compressed": processed_text, "ratio": len(processed_text) / len(text) if text else 0, "success": True, "rule_hits": hits}

# --- Transplanted Helper Functions ---

def detect_missing_numbers(original: str, compressed: str) -> List[str]:
    """Return numeric tokens present in original but missing from compressed output."""
    orig_tokens = _NUMBER_PATTERN.findall(original)
    comp_tokens = _NUMBER_PATTERN.findall(compressed)
    if not orig_tokens:
        return []
    orig_counts = Counter(orig_tokens)
    comp_counts = Counter(comp_tokens)
    missing = []
    seen = set()
    for token in orig_tokens:
        if token in seen:
            continue
        if orig_counts[token] > comp_counts.get(token, 0):
            missing.append(token)
        seen.add(token)
    return missing

def classify_skip_reason(text: str) -> str | None:
    clean = (text or "").strip()
    if not clean:
        return "too_short"

    tokens = clean.split()
    if len(tokens) <= 3 or len(clean) <= 12:
        return "too_short"

    non_space_chars = [c for c in clean if not c.isspace()]
    if non_space_chars:
        punctuation_set = set(string.punctuation + PUNCTUATION_EXTRA)
        numeric_symbol_count = sum(1 for c in non_space_chars if c.isdigit() or c in punctuation_set)
        if numeric_symbol_count / len(non_space_chars) >= 0.7:
            return "numeric_only"

    if len(tokens) <= 10 and len(clean) <= 50:
        return "already_compact"

    return None

def sanitize_raw_columns(columns: Iterable[str]) -> str:
    stripped = [col.strip() for col in columns if col]
    if not stripped:
        return ""
    return ",".join(stripped)

def detect_content_issues(
    original: str,
    compressed: str,
    *,
    sanitized: bool = False,
    raw_source: str = "",
) -> List[Tuple[str, str]]:
    issues: List[Tuple[str, str]] = []
    base_text = raw_source or original
    missing_numbers = detect_missing_numbers(base_text, compressed)
    if missing_numbers:
        preview = ", ".join(missing_numbers)
        issues.append(("data_loss", f"Numeric values missing after compression: {preview}"))
    if sanitized and raw_source and ("," in raw_source or "、" in raw_source):
        issues.append(("structure_loss", "Row sanitized from multiple CSV columns in RAW mode"))
    return issues

def ensure_log_files(log_file: Path, failure_log_file: Path) -> None:
    if not log_file.exists() or log_file.stat().st_size == 0:
        with log_file.open(mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "case_no",
                    "input_tokens",
                    "output_tokens",
                    "reduction",
                    "reduction_pass1",
                    "reduction_pass2",
                    "skip_reason",
                    "meaning_score",
                    "readability_score",
                    "error_type",
                    "comment",
                ]
            )
    if not failure_log_file.exists() or failure_log_file.stat().st_size == 0:
        with failure_log_file.open(mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["case_no", "original_text", "compressed_text", "error_type", "comment"])

def get_next_id(log_file: Path) -> int:
    if not log_file.exists() or log_file.stat().st_size == 0:
        return 1
    with log_file.open(mode="r", newline="", encoding="utf-8") as f:
        try:
            reader = csv.DictReader(f)
            ids = [int(row["case_no"]) for row in reader if row.get("case_no") and row["case_no"].isdigit()]
            return max(ids, default=0) + 1
        except (IOError, csv.Error):
            return 1

def evaluate_with_gemini(original: str, compressed: str) -> dict:
    if original == compressed:
        return {
            "meaning_score": 80.0,
            "readability_score": 85.0,
            "error_type": "none",
            "comment": "baseline evaluation (no compression)",
        }
    return {
        "meaning_score": 85.5,
        "readability_score": 90.0,
        "error_type": "none",
        "comment": "evaluation for compressed output",
    }

def resolve_error_type(default_error: str, issues: List[Tuple[str, str]]) -> str:
    if default_error and default_error != "none":
        return default_error
    if not issues:
        return default_error
    priority = {"data_loss": 3, "structure_loss": 2}
    return max(issues, key=lambda item: priority.get(item[0], 1))[0]

def summarize_results(log_file: Path, output_base_dir: Path, mode: str) -> None:
    if not log_file.exists() or log_file.stat().st_size == 0:
        print("\nNo log file found. Skipping summary.")
        return
    total_cases = 0
    failure_cases = 0
    reduction_rates: List[float] = []
    with log_file.open(mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total_cases += 1
            if row.get("error_type", "none") != "none":
                failure_cases += 1
            else:
                try:
                    reduction_rates.append(float(row.get("reduction", "0").replace("%", "")))
                except (ValueError, TypeError):
                    continue
    if total_cases == 0:
        print("\nLog contains no usable data. No summary available.")
        return
    failure_rate = (failure_cases / total_cases) * 100 if total_cases else 0.0
    avg_reduction = sum(reduction_rates) / len(reduction_rates) if reduction_rates else 0.0

    summary_data = {
        "mode": mode,
        "total_cases": total_cases,
        "failure_cases": failure_cases,
        "failure_rate": f"{failure_rate:.2f}%",
        "avg_reduction_success_only": f"{avg_reduction:.2f}%",
    }

    summary_file_path = output_base_dir / f"{mode}_summary.csv"
    with summary_file_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=summary_data.keys())
        writer.writeheader()
        writer.writerow(summary_data)

    print("\n==================== SUMMARY ====================")
    print(f"Mode: {mode}")
    print(f"Total cases: {total_cases}")
    print(f"Failures:    {failure_cases}")
    print(f"Failure rate:{failure_rate:7.2f}%")
    print(f"Avg reduction (success only): {avg_reduction:7.2f}%")
    print("=================================================")

# --- Main Data Processing Function ---
def process_samples(
    results: List[Dict],
    log_file: Path,
    failure_log_file: Path,
    output_base_dir: Path,
    mode: str,
    raw_mode: bool = False,
    ab_test_mode: bool = False, # Note: A/B test logic is not fully integrated with filters yet
    recompression_log_file: Path | None = None,
    enable_recompression: bool = False,
) -> None:
    ensure_log_files(log_file, failure_log_file)
    # ensure_log_has_extended_columns is not included as we are creating a new log format

    all_rule_hits = [] # New list to collect all rule hits
    for result in results:
        original = result['input']
        compressed = result['compressed']
        
        orig_tokens = len(original.split())
        comp_tokens = len(compressed.split())

        # This logic is simplified from run_test.py as filters handle compression
        skip_reason = None
        if compressed == original:
            skip_reason = "no_op"

        if orig_tokens > 0:
            reduction = round((1 - comp_tokens / orig_tokens) * 100, 2)
        else:
            reduction = 0.0
        
        reduction_str = f"{reduction}%"
        skip_reason_str = skip_reason or ""

        # Mock evaluation and issue detection
        eval_result = evaluate_with_gemini(original, compressed)
        issues = detect_content_issues(original, compressed)
        comment_text = eval_result["comment"]
        if skip_reason:
            comment_text = f"{comment_text} | skip_reason: {skip_reason}"
        if issues:
            issue_notes = "; ".join(message for _, message in issues)
            comment_text = f"{comment_text} | issues: {issue_notes}"

        log_error_type = resolve_error_type(eval_result["error_type"], issues)
        if skip_reason and (not log_error_type or log_error_type == "none"):
            log_error_type = "no_op"

        case_no = get_next_id(log_file)
        with log_file.open(mode="a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    case_no,
                    orig_tokens,
                    comp_tokens,
                    reduction,
                    "", # reduction_pass1 (空)
                    "", # reduction_pass2 (空)
                    skip_reason_str,
                    eval_result["meaning_score"],
                    eval_result["readability_score"],
                    log_error_type,
                    comment_text,
                ]
            )

        if log_error_type not in ["none", "no_op"]:
             with failure_log_file.open(mode="a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(
                    [
                        case_no,
                        original,
                        compressed,
                        log_error_type,
                        comment_text,
                    ]
                )

        if "rule_hits" in result:
            for hit in result["rule_hits"]:
                all_rule_hits.append({"id": case_no, "rule": hit["rule"]})

    write_rule_hits_log(all_rule_hits, output_base_dir, mode)
    summarize_results(log_file, output_base_dir, mode)

# --- Main Execution Block ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compression CLI with run-tag logging support")
    parser.add_argument("--mode", choices=["ai", "human", "common"], default="ai", help="実行モード (ai/human/common)")
    parser.add_argument("--input", type=Path, required=True, help="入力ファイルパス")
    parser.add_argument("--output-dir", default="logs", help="ログ出力ベースディレクトリ")
    parser.add_argument("--run-tag", default=None, help="ユニークな実行タグ（任意）")
    parser.add_argument("--rules-file", type=Path, default=None, help="CSV file containing rules to include.")
    parser.add_argument("--raw", action="store_true", help="Raw mode.")
    parser.add_argument("--ab-test", action="store_true", help="A/B test mode.")
    parser.add_argument("--recompress", action="store_true", help="Enable recompression.")
    args = parser.parse_args()

    selected_rules: set[str] | None = None
    if args.rules_file:
        try:
            import pandas as pd
        except ImportError as exc:  # pragma: no cover - guard for missing dependency
            print(f"[ERROR] Unable to import pandas for --rules-file: {exc}")
            sys.exit(1)

        try:
            df_rules = pd.read_csv(args.rules_file)
        except Exception as exc:
            print(f"[ERROR] Failed to read rules file {args.rules_file}: {exc}")
            sys.exit(1)

        if "rule" not in df_rules.columns:
            print(f"[ERROR] Rules file {args.rules_file} lacks a 'rule' column.")
            sys.exit(1)

        selected_rules = set(df_rules["rule"].dropna().astype(str))
        print(f" Limiting rules to {len(selected_rules)} from {args.rules_file}")
        if not selected_rules:
            print("[WARN] No rules found in the provided rules file.")

    globals()["SELECTED_RULES"] = selected_rules

    MODE_FUNCTIONS: Dict[str, Callable] = {
        "ai": filter_ai,
        "human": filter_human,
        "common": filter_common,
    }
    
    run_func_to_use = MODE_FUNCTIONS[args.mode]

    with open(args.input, encoding="utf-8") as f:
        lines = f.readlines()

    print(f"--- main: lines={lines}")
    results = [run_func_to_use(line.strip()) for line in lines]
    print(f"--- main: results={results}")

    project_dir = Path(__file__).parent

    output_base_dir = prepare_output_dir(project_dir / "logs" if args.output_dir is None else args.output_dir, args.run_tag)
    print(f"実行モード: {args.mode}")
    print(f"入力ファイル: {args.input}")
    print(f"ログ保存先: {output_base_dir}")

    log_file = output_base_dir / "compression_log.csv"
    failure_log_file = output_base_dir / "failures.csv"
    
    process_samples(
        results=results,
        log_file=log_file,
        failure_log_file=failure_log_file,
        output_base_dir=output_base_dir,
        mode=args.mode,
        raw_mode=args.raw,
        ab_test_mode=args.ab_test,
        recompression_log_file=project_dir / "recompression_log.csv" if args.recompress else None,
        enable_recompression=args.recompress,
    )
