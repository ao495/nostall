"""Codex postprocess hook for NoStall Gateway."""
from __future__ import annotations

import sys


def main() -> int:
    input_text = sys.stdin.read()
    if input_text is None:
        input_text = ""
    try:
        from nostall_gateway_full import run_gateway

        output = run_gateway(input_text)
        if output is None:
            output = input_text
    except Exception:
        output = input_text
    sys.stdout.write(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
