import csv
import string
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, Tuple

LOG_PATH = Path(__file__).with_name("compression_log.csv")
FAILURE_PATH = Path(__file__).with_name("failures.csv")
OUTPUT_PATH = Path(__file__).with_name("zero_cases.csv")
ALREADY_COMPACT_OUTPUT_PATH = Path(__file__).with_name("already_compact_cases.csv")
ALREADY_COMPACT_ANALYSIS_PATH = Path(__file__).with_name("already_compact_analysis.csv")

COLUMN_REDUCTION = "reduction"
COLUMN_CASE_NO = "case_no"
COLUMN_COMMENT = "comment"
COLUMN_ERROR_TYPE = "error_type"
COLUMN_ORIGINAL_TEXT = "original_text"
COLUMN_SKIP_REASON = "skip_reason"

PUNCTUATION_EXTRA = "。、，．：；！？・/\\-+*=~^%$#@&()[]{}<>"

REASON_EXPLANATIONS = {
    "already_compact": "??????????????????????????????????",
    "too_short": "??????????????????????????",
    "numeric_only": "???????????????????????????????",
    "missing_input": "????????????????????????????",
    "format_error": "??????????????????????????",
    "manual_skip": "???????????????????????????",
    "no_op": "???????????????????????????",
}

REASON_SUMMARY: Dict[str, Tuple[str, str]] = {
    "already_compact": ("????", "???????????????????????????"),
    "too_short": ("??????????", "???????????????????????"),
    "numeric_only": ("?????????", "??????????????????????"),
    "missing_input": ("?????????", "?????????????????????????"),
    "format_error": ("???????", "????CSV/????????????????"),
    "manual_skip": ("????????", "??????????????????????"),
    "no_op": ("????", "???????????????????????"),
    "uncategorized": ("???????", "????????????????"),
}

ZERO_CASE_FIELDS = [
    "case_no",
    "input_text",
    "reason",
    "reason_for_zero",
    "explanation",
    "suggested_rule",
    "token_length",
]


def is_zero_reduction(value: str) -> bool:
    if not value:
        return False
    normalized = value.strip().lower()
    return normalized in {"0", "0%", "0.0%", "0.00%"}


def load_zero_case_rows() -> list[dict]:
    if not LOG_PATH.exists() or LOG_PATH.stat().st_size == 0:
        return []
    with LOG_PATH.open(mode="r", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        return [row for row in reader if is_zero_reduction(row.get(COLUMN_REDUCTION, ""))]


def load_input_texts(case_nos: Iterable[str]) -> Dict[str, str]:
    mapping: Dict[str, str] = {}
    if not FAILURE_PATH.exists() or FAILURE_PATH.stat().st_size == 0:
        return mapping
    wanted = set(case_nos)
    with FAILURE_PATH.open(mode="r", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        for row in reader:
            case_no = row.get(COLUMN_CASE_NO, "")
            if case_no in wanted and case_no not in mapping:
                mapping[case_no] = row.get(COLUMN_ORIGINAL_TEXT, "")
    return mapping


def classify_reason(text: str) -> str:
    clean = (text or "").strip()
    if not clean:
        return "too_short"

    word_count = len(clean.split())
    if word_count <= 3 or len(clean) <= 12:
        return "too_short"

    non_space = [c for c in clean if not c.isspace()]
    if non_space:
        punctuation_set = set(string.punctuation + PUNCTUATION_EXTRA)
        numeric_symbol_count = sum(1 for c in non_space if c.isdigit() or c in punctuation_set)
        if numeric_symbol_count / len(non_space) >= 0.7:
            return "numeric_only"

    if word_count <= 10 and len(clean) <= 50:
        return "already_compact"

    return "uncategorized"


def describe_reason(reason: str, source_text: str) -> str:
    normalized = (reason or "").strip()
    explanation = REASON_EXPLANATIONS.get(normalized)
    clean_text = (source_text or "").strip()
    token_count = len(clean_text.split()) if clean_text else 0
    char_count = len(clean_text)

    if normalized == "already_compact":
        if token_count:
            return f"入力が{token_count}語（約{char_count}文字）と短く、既にまとまっていたため圧縮率が0%になりました。"
        return "入力が既にコンパクトと判断され、圧縮処理を行いませんでした。"
    if normalized == "too_short":
        if token_count:
            return f"入力が{token_count}語と短いため、圧縮処理をスキップしました。"
        return "入力文字数が少なすぎるため、圧縮処理をスキップしました。"
    if normalized == "numeric_only":
        return "数字や記号の比率が高く、文意を保った圧縮ができないためスキップしました。"

    if explanation:
        return explanation

    if normalized:
        return f"skip_reason='{normalized}' が記録されており、圧縮処理を実行しませんでした。"

    if clean_text:
        return "圧縮対象のテキストは取得できましたが、ログに理由が残っていません。"

    return "圧縮対象のテキストがなく、詳細な理由も不明です。"


def map_reason_summary(reason: str) -> Tuple[str, str]:
    normalized = (reason or "").strip()
    if normalized == "no_op":
        normalized = "already_compact"
    return REASON_SUMMARY.get(normalized, REASON_SUMMARY["uncategorized"])
def compute_metrics(text: str) -> dict:
    clean_text = (text or "").strip()
    tokens = clean_text.split()
    return {
        "token_count": len(tokens),
        "char_count": len(clean_text),
    }


def write_empty_zero_cases() -> None:
    with OUTPUT_PATH.open(mode="w", newline="", encoding="utf-8") as target:
        csv.DictWriter(target, fieldnames=ZERO_CASE_FIELDS).writeheader()


def save_already_compact_rows(rows: list[dict]) -> int:
    with ALREADY_COMPACT_OUTPUT_PATH.open(mode="w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=ZERO_CASE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def save_already_compact_analysis(rows: list[dict]) -> int:
    with ALREADY_COMPACT_ANALYSIS_PATH.open(mode="w", newline="", encoding="utf-8") as target:
        fieldnames = [
            "case_no",
            "input_text",
            "token_length",
            "reason_for_zero",
            "suggested_rule",
        ]
        writer = csv.DictWriter(target, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def extract_zero_cases() -> None:
    rows = load_zero_case_rows()
    if not rows:
        print("No zero-reduction cases found.")
        write_empty_zero_cases()
        save_already_compact_rows([])
        save_already_compact_analysis([])
        print("Summary: zero cases = 0")
        return

    case_nos = [row.get(COLUMN_CASE_NO, "") for row in rows if row.get(COLUMN_CASE_NO)]
    texts = load_input_texts(case_nos)

    already_compact_rows: list[dict] = []
    already_compact_analysis: list[dict] = []
    reason_counter: Counter[str] = Counter()

    with OUTPUT_PATH.open(mode="w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=ZERO_CASE_FIELDS)
        writer.writeheader()
        for row in rows:
            case_no = row.get(COLUMN_CASE_NO, "")
            if not case_no:
                continue
            input_text = texts.get(case_no, "")
            skip_reason = (row.get(COLUMN_SKIP_REASON, "") or "").strip()
            if skip_reason:
                reason = skip_reason
                classification_source = input_text or row.get(COLUMN_COMMENT, "")
            else:
                classification_source = input_text or row.get(COLUMN_COMMENT, "")
                reason = classify_reason(classification_source)

            explanation = describe_reason(reason, classification_source)
            summary_label, suggested_rule = map_reason_summary(reason)
            metrics = compute_metrics(classification_source)
            token_length = metrics["token_count"]
            reason_counter[summary_label] += 1

            record = {
                "case_no": case_no,
                "input_text": input_text,
                "reason": reason,
                "reason_for_zero": summary_label,
                "explanation": explanation,
                "suggested_rule": suggested_rule,
                "token_length": token_length,
            }
            writer.writerow(record)

            if reason in {"already_compact", "no_op"}:
                already_compact_rows.append(record)
                already_compact_analysis.append(
                    {
                        "case_no": case_no,
                        "input_text": classification_source,
                        "token_length": token_length,
                        "reason_for_zero": summary_label,
                        "suggested_rule": suggested_rule,
                    }
                )

    compact_count = save_already_compact_rows(already_compact_rows)
    analysis_count = save_already_compact_analysis(already_compact_analysis)
    total_zero = len(rows)

    print(f"Saved {total_zero} zero-reduction entries to {OUTPUT_PATH}")
    print(f"Extracted {compact_count} already-compact entries to {ALREADY_COMPACT_OUTPUT_PATH}")
    print(f"Wrote {analysis_count} entries to {ALREADY_COMPACT_ANALYSIS_PATH}")

    print("Summary:")
    for label, count in reason_counter.most_common():
        print(f"  {label}: {count}")


if __name__ == "__main__":
    extract_zero_cases()
