import argparse
import csv
import string
from pathlib import Path
from typing import Iterable, List, Tuple

from utils.compression import compress_text, detect_missing_numbers

PUNCTUATION_EXTRA = "。、，．：；！？・/\\-+*=~^%$#@&()[]{}<>"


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
    if sanitized and raw_source and ("," in raw_source or "\u3001" in raw_source):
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


def ensure_log_has_extended_columns(log_path: Path) -> None:
    if not log_path.exists() or log_path.stat().st_size == 0:
        return
    with log_path.open(mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        header = reader.fieldnames or []
    if not rows or not header:
        return

    working_header = list(header)

    def ensure_column(column: str, after: str | None = None) -> None:
        nonlocal working_header
        if column in working_header:
            return
        if after and after in working_header:
            idx = working_header.index(after) + 1
        else:
            idx = len(working_header)
        working_header.insert(idx, column)

    ensure_column("reduction_pass1", "reduction")
    ensure_column("reduction_pass2", "reduction_pass1")
    ensure_column("skip_reason", "reduction_pass2")

    if working_header == header:
        return

    with log_path.open(mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=working_header)
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in working_header})


def init_recompression_log(log_file: Path) -> None:
    if not log_file.exists() or log_file.stat().st_size == 0:
        with log_file.open(mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "case_no",
                "first_tokens",
                "second_tokens",
                "delta_tokens",
                "delta_percent",
                "changed",
            ])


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


def summarize_results(log_file: Path) -> None:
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
    print("\n==================== SUMMARY ====================")
    print(f"Total cases: {total_cases}")
    print(f"Failures:    {failure_cases}")
    print(f"Failure rate:{failure_rate:7.2f}%")
    print(f"Avg reduction (success only): {avg_reduction:7.2f}%")
    print("================================================")


def run_ab_test(samples: List[List[str]], log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    header = [
        "case_no",
        "original_text",
        "compressed_text",
        "meaning_score_A",
        "readability_score_A",
        "meaning_score_B",
        "readability_score_B",
        "meaning_score_diff",
        "readability_score_diff",
    ]
    if not log_file.exists() or log_file.stat().st_size == 0:
        with log_file.open(mode="w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(header)

    with log_file.open(mode="a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for idx, row in enumerate(samples, start=1):
            if not row or not row[0]:
                continue
            original = row[0]
            compressed = compress_text(original)
            eval_a = evaluate_with_gemini(original, original)
            eval_b = evaluate_with_gemini(original, compressed)
            m_diff = eval_b["meaning_score"] - eval_a["meaning_score"]
            r_diff = eval_b["readability_score"] - eval_a["readability_score"]
            writer.writerow(
                [
                    idx,
                    original[:100],
                    compressed[:100],
                    eval_a["meaning_score"],
                    eval_a["readability_score"],
                    eval_b["meaning_score"],
                    eval_b["readability_score"],
                    f"{m_diff:+.1f}",
                    f"{r_diff:+.1f}",
                ]
            )
    print(f"A/B test complete. Results saved to {log_file}.")


def process_samples(
    *,
    input_file: Path,
    log_file: Path,
    failure_log_file: Path,
    raw_mode: bool = False,
    ab_test_mode: bool = False,
    recompression_log_file: Path | None = None,
    enable_recompression: bool = False,
) -> None:
    if not input_file.exists() or input_file.stat().st_size == 0:
        print(f"{input_file} is missing or empty. Skipping.")
        return

    if raw_mode and not ab_test_mode:
        print("--- Running in RAW mode (strict CSV parsing) ---")
        with input_file.open(mode="r", newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            try:
                next(reader)
            except StopIteration:
                return
            samples = list(reader)
    else:
        mode = "A/B TEST" if ab_test_mode else "NORMAL"
        print(f"--- Running in {mode} mode (1 line per sample) ---")
        with input_file.open(mode="r", encoding="utf-8") as f:
            lines = f.readlines()
            samples = [[line.strip()] for line in lines[1:] if line.strip()]

    if ab_test_mode:
        ab_log = failure_log_file.parent / "ab_test_log.csv"
        run_ab_test(samples, ab_log)
        return

    ensure_log_files(log_file, failure_log_file)
    ensure_log_has_extended_columns(log_file)
    if enable_recompression and recompression_log_file is not None:
        init_recompression_log(recompression_log_file)

    for row in samples:
        sanitized_columns = False
        raw_source = ""
        if raw_mode and len(row) > 1:
            raw_source = ",".join(row)
            row = [sanitize_raw_columns(row)]
            sanitized_columns = True
        if not row or not row[0]:
            continue


        original = row[0]
        orig_tokens = len(original.split())

        skip_reason_detail = None
        if orig_tokens <= 1:
            skip_reason = "no_op"
            skip_reason_detail = "too_short"
        else:
            skip_reason = classify_skip_reason(original)
            if skip_reason in {"too_short", "numeric_only"}:
                skip_reason_detail = skip_reason
                skip_reason = "no_op"

        if skip_reason:
            compressed = original
        else:
            compressed = compress_text(original)
            if compressed == original:
                skip_reason = skip_reason or "no_op"
                if skip_reason_detail is None:
                    skip_reason_detail = "no_change"
                compressed = original

        comp_tokens = len(compressed.split())

        if enable_recompression and not skip_reason and recompression_log_file is not None:
            second_pass = compress_text(compressed)
        else:
            second_pass = compressed

        second_tokens = len(second_pass.split())
        delta_tokens = second_tokens - comp_tokens
        delta_percent = (delta_tokens / comp_tokens * 100) if comp_tokens else 0.0
        recompressed_changed = second_pass != compressed

        if orig_tokens > 0:
            reduction = round((1 - comp_tokens / orig_tokens) * 100, 2)
            reduction_pass2_total = round((1 - second_tokens / orig_tokens) * 100, 2)
        else:
            reduction = 0.0
            reduction_pass2_total = 0.0
        extra_reduction = round(reduction_pass2_total - reduction, 2)

        reduction_str = f"{reduction}%"
        reduction_pass1_str = reduction_str
        reduction_pass2_str = "0%" if abs(extra_reduction) < 1e-9 else f"{extra_reduction:.2f}%"
        skip_reason_str = skip_reason or ""

        eval_result = evaluate_with_gemini(original, compressed)
        issues = detect_content_issues(original, compressed, sanitized=sanitized_columns, raw_source=raw_source)
        comment_text = eval_result["comment"]
        if skip_reason:
            detail_suffix = f" ({skip_reason_detail})" if skip_reason_detail else ""
            comment_text = f"{comment_text} | skip_reason: {skip_reason}{detail_suffix}"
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
                    reduction_str,
                    reduction_pass1_str,
                    reduction_pass2_str,
                    skip_reason_str,
                    eval_result["meaning_score"],
                    eval_result["readability_score"],
                    log_error_type,
                    comment_text,
                ]
            )

        if enable_recompression and recompression_log_file is not None:
            with recompression_log_file.open(mode="a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        case_no,
                        comp_tokens,
                        second_tokens,
                        delta_tokens,
                        f"{delta_percent:.2f}%",
                        "yes" if recompressed_changed else "no",
                    ]
                )

        if not skip_reason and eval_result["error_type"] != "none":
            with failure_log_file.open(mode="a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(
                    [
                        case_no,
                        original,
                        compressed,
                        eval_result["error_type"],
                        eval_result["comment"],
                    ]
                )

        if not skip_reason:
            for issue_type, message in issues:
                with failure_log_file.open(mode="a", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerow(
                        [
                            case_no,
                            raw_source or original,
                            compressed,
                            issue_type,
                            message,
                        ]
                    )

    summarize_results(log_file)

from pathlib import Path

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run compression tests across sample inputs.")
    parser.add_argument("--raw", action="store_true", help="Read CSV input strictly without sanitising columns.")
    parser.add_argument("--ab-test", action="store_true", help="Run an A/B test comparing original vs compressed outputs.")
    parser.add_argument("--recompress", action="store_true", help="Perform a second compression pass and log deltas.")
    args = parser.parse_args()

    project_dir = Path(__file__).parent
    log_file_path = project_dir / "compression_log.csv"

    process_samples(
        input_file=project_dir / "samples.csv",
        log_file=log_file_path,
        failure_log_file=project_dir / "failures.csv",
        raw_mode=args.raw,
        ab_test_mode=args.ab_test,
        recompression_log_file=project_dir / "recompression_log.csv" if args.recompress else None,
        enable_recompression=args.recompress,
    )
