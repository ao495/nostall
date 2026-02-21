import math
import re

from no_stall.mini_factory.base_template import MiniTemplate, MiniInstance


def _token_sets(text: str):
    tokens = re.findall(r"\w+", text)
    for i in range(len(tokens)):
        yield tokens[i].lower()
        if i + 1 < len(tokens):
            yield f"{tokens[i].lower()} {tokens[i + 1].lower()}"


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union


def _summarize(text: str, limit: int):
    words = text.split()
    if len(words) <= limit:
        return text
    return " ".join(words[:limit]) + "..."


def _mode_bonus(tuning):
    if getattr(tuning, "role", "") == "experimental_variation":
        return 0.05
    if getattr(tuning, "role", "") == "mirror_clone":
        return 0.02
    return 0.0


class Template(MiniTemplate):
    def instantiate(self, tuning):
        mini = MiniInstance()
        goal_tokens = set()

        def run(goal: str, text: str):
            nonlocal goal_tokens
            goal_tokens = {token.lower() for token in re.findall(r"\w+", goal or "")}
            text_tokens = {token.lower() for token in re.findall(r"\w+", text)}
            window_scores = (
                _jaccard({window}, goal_tokens)
                for window in _token_sets(text)
            )
            base_similarity = max(
                _jaccard(goal_tokens, text_tokens),
                max(window_scores, default=0.0) * 0.9,
            )
            mode_bias = _mode_bonus(tuning)
            score = min(1.0, base_similarity + mode_bias)
            summary_limit = max(
                8,
                math.floor(
                    tuning.trim_upper_bound * 120
                    + tuning.trim_aggressiveness * 30
                ),
            )
            aligned_text = text
            if score < tuning.alignment_threshold:
                aligned_text = _summarize(text, limit=summary_limit)
            window_hits = sum(
                1
                for window in _token_sets(text)
                if _jaccard({window}, goal_tokens) >= 0.4
            )
            return {
                "alignment_score": round(score, 3),
                "summary": aligned_text,
                "window_hits": window_hits,
                "mode": getattr(tuning, "mode", "OS-A"),
                "role": getattr(tuning, "role", "stable_core"),
            }

        mini.run = run
        return mini
