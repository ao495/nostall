import re

from no_stall.mini_factory.base_template import MiniTemplate, MiniInstance


def _split_sentences(text: str):
    return [s.strip() for s in re.split(r"[。．！？!?\\.]+", text) if s.strip()]


def _token_set(text: str):
    return {token.lower() for token in re.findall(r"\\w+", text)}


class Template(MiniTemplate):
    def instantiate(self, tuning):
        mini = MiniInstance()

        def run(goal: str, text: str):
            sentences = _split_sentences(text)
            trimmed = []
            prev_tokens = set()
            for sentence in sentences:
                tokens = _token_set(sentence)
                if not tokens:
                    continue
                overlap = len(tokens & prev_tokens) / max(len(tokens), 1)
                if overlap >= tuning.trim_lower_bound:
                    continue
                trimmed.append(sentence)
                prev_tokens |= tokens
            trimmed_text = "。".join(trimmed)
            reduction = 1.0 - (len(trimmed_text) / max(len(text), 1))
            return {"trimmed_text": trimmed_text, "reduction_ratio": max(0.0, reduction)}

        mini.run = run
        return mini
