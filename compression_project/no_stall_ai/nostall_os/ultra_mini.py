"""Ultra Mini pipeline helpers for NoStall."""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Iterable, List, Mapping

_SENTENCE_SPLIT_RE = re.compile(r'(?<=[。．！？!?\.])+\s+|\\n+')
_NOISE_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in [
        r'^つまり',
        r'^要するに',
        r'^結局のところ',
        r'^なお',
        r'^ちなみに',
        r'非常に',
        r'とても',
        r'かなり',
    ]
]

_FILLER_RE = re.compile(r'\b(?:just|really|simply|actually|obviously|definitely)\b', re.IGNORECASE)


def _split_into_sentences(text: str) -> List[str]:
    if not text:
        return []
    chunks = [chunk.strip() for chunk in _SENTENCE_SPLIT_RE.split(text) if chunk and chunk.strip()]
    if not chunks:
        return [text.strip()]
    return chunks


def _token_set(text: str) -> set:
    tokens = re.findall(r"\w+", text.lower())
    return set(tokens)


def _similarity(a: str, b: str) -> float:
    a_tokens = _token_set(a)
    b_tokens = _token_set(b)
    if not a_tokens or not b_tokens:
        return 0.0
    intersection = a_tokens & b_tokens
    return len(intersection) / max(len(a_tokens), len(b_tokens))


def _clean_sentence(text: str) -> str:
    return _FILLER_RE.sub("", text).strip()


def _calc_length(blocks: List[Dict[str, Any]]) -> int:
    return sum(len(block.get("content", "")) for block in blocks)


class StructureAlignmentMini:
    def align(self, task: str, raw_output: str, goal: str, context: Dict[str, Any]) -> Dict[str, Any]:
        sentences = _split_into_sentences(raw_output)
        if not sentences:
            sentences = [raw_output]
        goal_text = goal or task or ""
        scored = sorted(
            ((_similarity(sentence, goal_text), sentence) for sentence in sentences),
            key=lambda item: item[0],
            reverse=True,
        )
        top_sentences = [item[1].strip() for item in scored[:3]]
        while len(top_sentences) < 3:
            top_sentences.append("")
        structured = [
            {"label": l, "content": top_sentences[idx], "type": l}
            for idx, l in enumerate(("core", "reason", "support"))
        ]
        alignment_score = _similarity(raw_output, goal_text)
        drift_signal = max(0.0, float(context.get("drift_hint", 0.0)) - alignment_score)
        return {
            "structured": structured,
            "alignment_score": alignment_score,
            "drift_signal": drift_signal,
            "meta": {
                "timestamp": datetime.now().isoformat(),
                "original_length": len(raw_output),
                "structured_length": _calc_length(structured),
            },
        }


class RedundancyTrimMini:
    def apply(self, data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        structured = data.get("structured", [])
        drift = float(data.get("drift_signal", 0.0))
        trimmed_blocks: List[Dict[str, Any]] = []
        for block in structured:
            sentences = _split_into_sentences(block.get("content", ""))
            kept = []
            prev = ""
            for sentence in sentences:
                cleaned = _clean_sentence(sentence)
                if not cleaned:
                    continue
                if self._is_redundant(cleaned, prev, drift):
                    continue
                kept.append(cleaned)
                prev = cleaned
            trimmed_blocks.append({**block, "content": " ".join(kept).strip()})
        reduction_ratio = self._calc_ratio(structured, trimmed_blocks)
        return {
            "structured": trimmed_blocks,
            "alignment_score": data.get("alignment_score", 0.0),
            "drift_signal": max(0.0, drift),
            "meta": {
                "reduction_ratio": reduction_ratio,
            },
        }

    @staticmethod
    def _is_redundant(sentence: str, previous: str, drift: float) -> bool:
        if previous and _similarity(sentence, previous) > 0.85:
            return True
        if any(pattern.search(sentence) for pattern in _NOISE_PATTERNS):
            return True
        if len(sentence.split()) > 40 and drift > 0.25:
            return True
        return False

    @staticmethod
    def _calc_ratio(before: List[Dict[str, Any]], after: List[Dict[str, Any]]) -> float:
        before_len = _calc_length(before)
        after_len = _calc_length(after)
        if before_len == 0:
            return 0.0
        return max(0.0, min(1.0, (before_len - after_len) / before_len))


class MisalignmentMini:
    def apply(self, data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        structured = data.get("structured", [])
        alignment_score = float(data.get("alignment_score", 0.0))
        core_text = structured[0]["content"] if structured else ""
        goal = str(context.get("goal", ""))
        goal_sim = _similarity(core_text, goal)
        semantic_drift = abs(alignment_score - goal_sim)
        misalignment_signal = min(1.0, semantic_drift * 1.2)
        severity = self._severity_level(misalignment_signal)
        return {
            "structured": structured,
            "alignment_score": alignment_score,
            "misalignment_signal": misalignment_signal,
            "should_realign": severity != "low",
            "severity": severity,
            "meta": {
                "semantic_drift": semantic_drift,
                "goal_similarity": goal_sim,
            },
        }

    @staticmethod
    def _severity_level(signal: float) -> str:
        if signal < 0.12:
            return "low"
        if signal < 0.26:
            return "mid"
        return "high"


def _mean(values: Iterable[float]) -> float:
    nums = [v for v in values if isinstance(v, (int, float))]
    if not nums:
        return 0.0
    return sum(nums) / len(nums)


def _variance(values: Iterable[float]) -> float:
    nums = [v for v in values if isinstance(v, (int, float))]
    if len(nums) < 2:
        return 0.0
    mean = _mean(nums)
    return sum((v - mean) ** 2 for v in nums) / len(nums)


def _derivative(values: Iterable[float]) -> float:
    nums = [float(v) for v in values if isinstance(v, (int, float))]
    if len(nums) < 2:
        return 0.0
    return nums[-1] - nums[-2]


@dataclass
class TuningParams:
    similarity_threshold: float = 0.60
    redundancy_threshold: float = 0.85
    semantic_drift_mid: float = 0.14
    semantic_drift_high: float = 0.24
    punish_factor: float = 1.2
    ultra_mini_weight_on_sync: float = 0.22
    force_single_mini_threshold: float = 0.35

    def clamp(self) -> None:
        self.similarity_threshold = _clamp(self.similarity_threshold, 0.50, 0.70)
        self.redundancy_threshold = _clamp(self.redundancy_threshold, 0.70, 0.95)
        self.semantic_drift_mid = _clamp(self.semantic_drift_mid, 0.08, 0.20)
        self.semantic_drift_high = _clamp(self.semantic_drift_high, 0.18, 0.35)
        self.punish_factor = _clamp(self.punish_factor, 0.8, 2.0)
        self.ultra_mini_weight_on_sync = _clamp(self.ultra_mini_weight_on_sync, 0.05, 0.40)
        self.force_single_mini_threshold = _clamp(self.force_single_mini_threshold, 0.25, 0.45)

    def to_dict(self) -> Dict[str, float]:
        return {
            "similarity_threshold": self.similarity_threshold,
            "redundancy_threshold": self.redundancy_threshold,
            "semantic_drift_mid": self.semantic_drift_mid,
            "semantic_drift_high": self.semantic_drift_high,
            "punish_factor": self.punish_factor,
            "ultra_mini_weight_on_sync": self.ultra_mini_weight_on_sync,
            "force_single_mini_threshold": self.force_single_mini_threshold,
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TuningParams":
        if not data:
            return cls()
        return cls(
            similarity_threshold=float(data.get("similarity_threshold", 0.60)),
            redundancy_threshold=float(data.get("redundancy_threshold", 0.85)),
            semantic_drift_mid=float(data.get("semantic_drift_mid", 0.14)),
            semantic_drift_high=float(data.get("semantic_drift_high", 0.24)),
            punish_factor=float(data.get("punish_factor", 1.2)),
            ultra_mini_weight_on_sync=float(data.get("ultra_mini_weight_on_sync", 0.22)),
            force_single_mini_threshold=float(data.get("force_single_mini_threshold", 0.35)),
        )


class TuningPolicy:
    WINDOW = 20

    @classmethod
    def tune(cls, state: Dict[str, Any], params: TuningParams) -> TuningParams:
        history = (state.get("ultra_mini_history") or [])[-cls.WINDOW :]
        sigma_history = (state.get("sync_sigma_history") or [])[-cls.WINDOW :]
        drift_history = (state.get("drift_history") or [])[-cls.WINDOW :]

        if not history:
            return params

        avg_align = _mean(item.get("alignment_score", 0.0) for item in history)
        avg_reduce = _mean(item.get("meta", {}).get("reduction_ratio", 0.0) for item in history)
        avg_mis = _mean(item.get("misalignment_signal", 0.0) for item in history)
        avg_drift = _mean(item.get("meta", {}).get("semantic_drift", 0.0) for item in history)
        sigma_var = _variance(sigma_history)
        drift_growth = _derivative(drift_history)
        target_sigma_var = float(state.get("target_sigma_var", 0.02))

        if avg_align < 0.58:
            params.similarity_threshold -= 0.02
        elif avg_reduce > 0.42:
            params.similarity_threshold += 0.02

        if avg_reduce > 0.50:
            params.redundancy_threshold += 0.03
        elif avg_reduce < 0.12:
            params.redundancy_threshold -= 0.03

        if avg_drift > 0.18:
            params.semantic_drift_mid += 0.01
            params.semantic_drift_high += 0.015
        elif avg_mis < 0.10:
            params.semantic_drift_mid -= 0.01
            params.semantic_drift_high -= 0.01

        if avg_mis > 0.26:
            params.punish_factor += 0.10
        if avg_mis > 0.40:
            params.ultra_mini_weight_on_sync += 0.05

        if drift_growth > 0.10:
            params.ultra_mini_weight_on_sync += 0.05
        elif sigma_var < target_sigma_var:
            params.ultra_mini_weight_on_sync *= 0.95

        if avg_mis > 0.30:
            params.force_single_mini_threshold -= 0.03
        elif avg_mis < 0.10:
            params.force_single_mini_threshold += 0.02

        params.clamp()
        return params


def _clamp(value: float, min_value: float, max_value: float) -> float:
    return max(min_value, min(max_value, value))
