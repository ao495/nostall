import re

from no_stall.mini_factory.base_template import MiniTemplate, MiniInstance


def _split_sentences(text: str):
    chunks = re.split(r"[。．！？!?\.]+", text)
    return [chunk.strip() for chunk in chunks if chunk and chunk.strip()]


def _token_set(text: str):
    return {token.lower() for token in re.findall(r"\w+", text)}


class Template(MiniTemplate):
    def instantiate(self, tuning):
        mini = MiniInstance()

        def run(goal: str, text: str):
            sentences = _split_sentences(text)
            if not sentences:
                return {
                    "trimmed_text": text,
                    "reduction_ratio": 0.0,
                    "kept_sentences": [],
                    "mode": getattr(tuning, "mode", "OS-A"),
                }

            trimmed = [sentences[0]]
            prev_tokens = _token_set(sentences[0])
            threshold = max(0.3, min(0.8, 1.0 - tuning.trim_aggressiveness))
            kept = [sentences[0]]

            for sentence in sentences[1:]:
                tokens = _token_set(sentence)
                if not tokens:
                    continue
                overlap = len(tokens & prev_tokens) / max(len(tokens), 1)
                if overlap >= threshold:
                    continue
                trimmed.append(sentence)
                prev_tokens |= tokens
                kept.append(sentence)

            trimmed_text = "。".join(trimmed)
            reduction_ratio = 1.0 - (
                len(trimmed_text) / max(len(text), 1)
            )
            reduction_ratio = max(0.0, min(1.0, reduction_ratio))
            return {
                "trimmed_text": trimmed_text,
                "reduction_ratio": reduction_ratio,
                "kept_sentences": kept,
                "mode": getattr(tuning, "mode", "OS-A"),
                "threshold": round(threshold, 3),
            }

        mini.run = run
        return mini
