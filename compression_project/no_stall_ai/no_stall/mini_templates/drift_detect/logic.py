import re

from no_stall.mini_factory.base_template import MiniTemplate, MiniInstance


NEGATIONS = {"not", "no", "never", "cannot", "can't", "nein", "ない", "無い"}


def _token_set(text: str):
    return {token.lower() for token in re.findall(r"\\w+", text)}


def _calculate_drift(goal: str, text: str) -> float:
    goal_tokens = _token_set(goal)
    text_tokens = _token_set(text)
    if not text_tokens:
        return 0.0
    novel = text_tokens - goal_tokens
    drift = len(novel) / max(len(text_tokens), 1)
    return min(1.0, drift)


class Template(MiniTemplate):
    def instantiate(self, tuning):
        mini = MiniInstance()

        def run(goal: str, text: str):
            drift_score = _calculate_drift(goal, text)
            negation_flag = any(word in text.lower() for word in NEGATIONS)
            signals = {"negation": negation_flag, "topic_shift": drift_score > tuning.misalignment_lower_bound}
            return {"drift": drift_score, "signals": signals, "text": text}

        mini.run = run
        return mini
