import math
import re

from no_stall.mini_factory.base_template import MiniTemplate, MiniInstance


def _token_set(text: str):
    return {token.lower() for token in re.findall(r"\\w+", text)}


def _similarity(a: str, b: str):
    a_tokens = _token_set(a)
    b_tokens = _token_set(b)
    if not a_tokens or not b_tokens:
        return 0.0
    inter = len(a_tokens & b_tokens)
    union = max(len(a_tokens), len(b_tokens))
    return inter / union


def _summarize(text: str, word_limit: int = 40):
    words = text.split()
    if len(words) <= word_limit:
        return text
    return " ".join(words[:word_limit]) + "..."


class Template(MiniTemplate):
    def instantiate(self, tuning):
        mini = MiniInstance()
        mini.thresholds = {"alignment_threshold": tuning.alignment_threshold}

        def run(goal: str, text: str):
            score = _similarity(goal, text)
            aligned_text = text
            if score < tuning.alignment_threshold:
                aligned_text = _summarize(text, word_limit=math.floor(tuning.trim_upper_bound * 100))
            return {"alignment_score": score, "text": aligned_text}

        mini.run = run
        return mini
