"""NoStall CLI formatter: stdin -> run_gateway -> unified diff."""
from __future__ import annotations

import difflib
import re
import sys
from typing import List


def extract_first_code_block(text: str) -> str:
    match = re.search(r"```(?:[a-zA-Z0-9_+-]+)?\s*\n(.*?)```", text, re.DOTALL)
    if not match:
        return text
    return match.group(1).strip("\n")


def build_prompt(code: str) -> str:
    return (
        "あなたはコードフォーマッタ兼リファクタ支援です。"
        "与えられたコードを、意味を変えずに読みやすく改善してください。"
        "改善内容: 整形、命名改善、コメント補完。"
        "出力は改善後のコードのみ。説明や前置きは禁止。\n\n"
        "対象コード:\n"
        "```text\n"
        f"{code}\n"
        "```"
    )


def unified_diff(original: str, improved: str) -> str:
    orig_lines = original.splitlines()
    new_lines = improved.splitlines()
    diff_lines: List[str] = list(
        difflib.unified_diff(orig_lines, new_lines, fromfile="original", tofile="formatted", lineterm="")
    )
    if not diff_lines:
        return ""
    return "\n".join(diff_lines) + "\n"


def main() -> int:
    original = sys.stdin.read()
    if original is None:
        original = ""
    if not original.strip():
        return 0
    try:
        from nostall_gateway_full import run_gateway

        prompt = build_prompt(original)
        result = run_gateway(prompt)
        if result is None:
            return 0
        improved = extract_first_code_block(str(result)).strip("\n")
        if not improved:
            return 0
        diff_text = unified_diff(original, improved)
        if diff_text:
            sys.stdout.write(diff_text)
        return 0
    except Exception:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
