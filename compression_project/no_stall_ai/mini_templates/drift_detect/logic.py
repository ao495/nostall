import re

from no_stall.mini_factory.base_template import MiniTemplate, MiniInstance

NEGATIONS = {"not", "no", "never", "cannot", "can't", "nein", "ない", "無い"}


def _token_list(text: str):
    return [token.lower() for token in re.findall(r"\w+", text)]


class Template(MiniTemplate):
    def instantiate(self, tuning):
        mini = MiniInstance()

        def run(goal: str, text: str):
            goal_tokens = set(_token_list(goal))
            text_tokens = _token_list(text)
            novel_tokens = list(
                dict.fromkeys(token for token in text_tokens if token not in goal_tokens)
            )
            drift_base = (
                len(novel_tokens) / max(len(text_tokens), 1)
            )
            drift_score = min(
                1.0,
                drift_base * tuning.drift_sensitivity
                + (1 - drift_base) * 0.05,
            )
            topic_shift = drift_score > tuning.misalignment_lower_bound
            negation_flag = any(token in NEGATIONS for token in text_tokens)
            signals = {
                "topic_shift": topic_shift,
                "negation": negation_flag,
                "novel_tokens": novel_tokens[:6],
                "sigma_target": getattr(tuning, "sigma_target", 0.1),
            }
            return {
                "drift": round(drift_score, 3),
                "signals": signals,
                "mode": getattr(tuning, "mode", "OS-A"),
                "role": getattr(tuning, "role", "stable_core"),
            }

        mini.run = run
        return mini
