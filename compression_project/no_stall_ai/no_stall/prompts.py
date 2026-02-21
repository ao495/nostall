"""Standard prompts used when redirecting stalled reasoning."""

from __future__ import annotations

from typing import Dict

PROMPTS: Dict[str, str] = {
    "clarify": "You may be repeating. Restate the main goal in one sentence.",
    "invert": "Try the opposite assumption or viewpoint.",
    "summarize": "Summarize all reasoning so far in 3 bullet points, then restart.",
    "self_explain": "Summarize your current reasoning status and propose next three options.",
    "context_full": "Context window nearly full. Summarize recent content and restart concisely.",
}
