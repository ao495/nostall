"""Day 2 self-improving loop that wires Minis, Distiller, and SyncField hooks."""

from __future__ import annotations

import json
import logging
import os
import random
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

try:
    from no_stall.parallel_dispatch import ParallelDispatcher
except ImportError:  # pragma: no cover
    ParallelDispatcher = None

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="[day2-loop] %(message)s")

ROOT_DIR = Path(__file__).resolve().parents[1]
MINI_REGISTRY_PATH = ROOT_DIR / "configs" / "mini_registry.json"
LAW_HISTORY_PATH = Path(__file__).resolve().parent / "day2_law_history.json"
SYNCFIELD_PATH = Path(__file__).resolve().parent / "day2_syncfield.json"

OPERATION_MAP: Dict[str, str] = {
    "generate": "problem_generation",
    "code_patch": "code_patch",
    "evaluation": "evaluation",
    "distill": "distill",
}

DEFAULT_PROBLEM = "Write a Python function that reverses a string."
DEFAULT_SOLUTION = "def reverse_string(s):\n    return s[::-1]"
DEFAULT_EVALUATION_SCORE = 0.5


@dataclass
class MiniDescriptor:
    mini_id: str
    host: str
    port: int
    skills: Dict[str, float]
    metadata: Dict[str, Any] = field(default_factory=dict)

    def score_for_skill(self, skill: str) -> float:
        return self.skills.get(skill, 0.0)


class MiniRegistry:
    """Config-driven representation of available Minis."""

    def __init__(self, descriptors: Iterable[MiniDescriptor]) -> None:
        self._descriptors = list(descriptors)

    @classmethod
    def load(cls, path: Path) -> "MiniRegistry":
        if not path.exists():
            logger.warning("Mini registry not found at %s", path)
            return cls([])
        raw = json.loads(path.read_text(encoding="utf-8"))
        descriptors: List[MiniDescriptor] = []
        for entries in raw.values():
            for entry in entries:
                descriptors.append(
                    MiniDescriptor(
                        mini_id=entry.get("mini_id", entry.get("id", "unnamed")),
                        host=entry.get("host", "127.0.0.1"),
                        port=int(entry.get("port", entry.get("ports", 0) or 0)),
                        skills=entry.get("skills", {}),
                        metadata={k: v for k, v in entry.items() if k not in {"mini_id", "host", "port", "skills"}},
                    )
                )
        return cls(descriptors)

    def descriptors(self) -> List[MiniDescriptor]:
        return list(self._descriptors)


@dataclass(frozen=True)
class MiniCallResult:
    mini_id: str
    payload: Dict[str, Any]
    response: Dict[str, Any]


def _fallback_response(skill: str, prompt: str, payload: Dict[str, Any], fallback_text: str, fallback_score: float) -> Dict[str, Any]:
    quality = max(0.0, min(1.0, fallback_score))
    hint = prompt[:140].replace("\n", " ")
    return {
        "result": fallback_text,
        "content": f"[fallback {skill}] {hint} ... {fallback_text}",
        "score": quality,
        "summary": f"Fallback {skill} result",
        "metadata": payload,
        "meta": {"path": "fallback", "skill": skill},
    }


class MiniOrchestrator:
    """Routes skill requests through a ParallelDispatcher when available."""

    def __init__(self, registry: MiniRegistry) -> None:
        self.registry = registry
        self.dispatcher = self._load_dispatcher()

    def _load_dispatcher(self) -> Optional[ParallelDispatcher]:
        if ParallelDispatcher is None:
            return None
        hub = os.getenv("NOSTALL_PARALLEL_HUB", "http://127.0.0.1:8100")
        try:
            return ParallelDispatcher(
                hub_api_url=hub,
                top_k=3,
                timeout_sec=int(os.getenv("NOSTALL_PARALLEL_TIMEOUT", "25")),
                min_candidates=1,
                log_dir="logs/parallel_dispatch",
                ai_judge_enabled=False,
            )
        except Exception as exc:
            logger.warning("ParallelDispatcher unavailable: %s", exc)
            return None

    def _candidates(self, skill: str) -> List[Tuple[str, Dict[str, Any]]]:
        descriptors = sorted(
            self.registry.descriptors(),
            key=lambda desc: desc.score_for_skill(skill),
            reverse=True,
        )
        candidates: List[Tuple[str, Dict[str, Any]]] = []
        for desc in descriptors:
            candidates.append(
                (
                    desc.mini_id,
                    {
                        "host": desc.host,
                        "port": desc.port,
                        "skills": desc.skills,
                        **desc.metadata,
                    },
                )
            )
        if not candidates and descriptors:
            desc = descriptors[0]
            candidates.append(
                (desc.mini_id, {"host": desc.host, "port": desc.port, **desc.metadata})
            )
        if self.dispatcher:
            top_k = max(1, getattr(self.dispatcher, "top_k", 1))
            return candidates[:top_k]
        return candidates[:1]

    def _is_supported_mini(self, mini_id: str, skill: str) -> bool:
        for descriptor in self.registry.descriptors():
            if descriptor.mini_id != mini_id:
                continue
            if skill in descriptor.skills:
                return True
            if descriptor.score_for_skill(skill) > 0.0:
                return True
        return False

    def _normalize_hub_result(self, response: Dict[str, Any], skill: str) -> Dict[str, Any]:
        parallel_meta = response.get("_parallel", {}) or {}
        final_score = response.get("final_score") or response.get("score") or response.get("base_score") or 0.0
        normalized_meta = {
            "path": "parallel_hub",
            "skill": skill,
            "operation": response.get("operation"),
            "confidence": float(final_score),
            "winner": response.get("winner_mini_id"),
            "parallel": parallel_meta,
        }
        normalized_meta = {k: v for k, v in normalized_meta.items() if v is not None}
        result_text = str(response.get("result") or response.get("content") or "")
        return {
            "mini": response.get("winner_mini_id") or "parallel",
            "result": result_text,
            "content": result_text,
            "score": float(final_score),
            "meta": normalized_meta,
        }

    def _call_dispatcher(
        self,
        skill: str,
        prompt: str,
        payload: Dict[str, Any],
        candidates: List[Tuple[str, Dict[str, Any]]],
    ) -> Optional[MiniCallResult]:
        if not self.dispatcher:
            logger.debug("ParallelDispatcher not configured; skipping hub path.")
            return None
        min_candidates = max(1, getattr(self.dispatcher, "min_candidates", 1))
        if len(candidates) < min_candidates:
            logger.warning("Not enough hub candidates: %d < %d", len(candidates), min_candidates)
            return None
        operation = OPERATION_MAP.get(skill, skill)
        try:
            response = self.dispatcher.dispatch(prompt, operation, candidates, skill_tag=skill)
        except Exception as exc:
            logger.warning("Hub unreachable: %s", exc)
            return None
        if response.get("status") != "ok":
            logger.warning("Dispatcher error: %s", response.get("message"))
            return None
        normalized = self._normalize_hub_result(response, skill)
        mini_id = normalized.get("mini") or response.get("winner_mini_id") or "parallel"
        if not self._is_supported_mini(mini_id, skill):
            logger.warning("Dispatcher returned unsupported mini=%s for skill=%s", mini_id, skill)
            return None
        logger.info("Hub path active: mini=%s skill=%s", mini_id, skill)
        return MiniCallResult(mini_id, payload, normalized)

    def _allows_hub(self, phase_policy: Optional[Dict[str, Any]]) -> bool:
        if not phase_policy:
            return True
        weighting = phase_policy.get("weighting", {})
        mini_weight = weighting.get("mini", 0.0)
        hub_weight = weighting.get("hub", 0.0)
        return hub_weight >= mini_weight

    def request(
        self,
        skill: str,
        prompt: str,
        fallback_text: str,
        fallback_score: float,
        phase_policy: Optional[Dict[str, Any]] = None,
    ) -> MiniCallResult:
        payload = {"skill": skill, "prompt": prompt, "issued_at": datetime.now(timezone.utc).isoformat()}
        candidates = self._candidates(skill)
        hub_result = None
        if self._allows_hub(phase_policy):
            hub_result = self._call_dispatcher(skill, prompt, payload, candidates)
        else:
            weighting = phase_policy.get("weighting", {}) if phase_policy else {}
            logger.info(
                "Phase policy prefers minis today (mini=%s hub=%s)",
                weighting.get("mini"),
                weighting.get("hub"),
            )
        if hub_result:
            return hub_result
        logger.warning("MiniOrchestrator fallback path used: hub unavailable/invalid for %s", skill)
        # fallback
        fallback_descriptor = candidates[0][0] if candidates else "fallback"
        return MiniCallResult(
            fallback_descriptor,
            payload,
            _fallback_response(skill, prompt, payload, fallback_text, fallback_score),
        )


def generate_problem(
    orchestrator: MiniOrchestrator, phase_policy: Optional[Dict[str, Any]] = None
) -> str:
    prompt = (
        "Imagine a Day-2 coding challenge for building a reliable loop. "
        "Focus on manipulating strings and describe the expected output."
    )
    result = orchestrator.request(
        "generate", prompt, DEFAULT_PROBLEM, 0.65, phase_policy=phase_policy
    )
    return str(result.response.get("result") or result.response.get("content") or DEFAULT_PROBLEM).strip()


def solve_problem(
    problem: str,
    orchestrator: MiniOrchestrator,
    phase_policy: Optional[Dict[str, Any]] = None,
) -> str:
    prompt = (
        f"Problem:\n{problem}\nProvide a Python solution that is correct, concise, and easy to maintain."
    )
    result = orchestrator.request(
        "code_patch", prompt, DEFAULT_SOLUTION, 0.75, phase_policy=phase_policy
    )
    return str(result.response.get("result") or result.response.get("content") or DEFAULT_SOLUTION).strip()


def evaluate(
    problem: str,
    solution: str,
    orchestrator: MiniOrchestrator,
    phase_policy: Optional[Dict[str, Any]] = None,
) -> float:
    prompt = (
        "Evaluate the submitted solution for correctness, clarity, and maintainability. "
        f"Problem:\n{problem}\nSolution:\n{solution}\n"
    )
    result = orchestrator.request(
        "evaluation", prompt, "", DEFAULT_EVALUATION_SCORE, phase_policy=phase_policy
    )
    score = result.response.get("score") or result.response.get("final_score")
    if score is None:
        score = round(min(1.0, len(solution) / max(len(problem), 1) * 0.15), 2)
    return max(0.0, min(1.0, float(score)))


def distill_experience(
    problem: str,
    solution: str,
    quality: float,
    orchestrator: MiniOrchestrator,
    phase_policy: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    prompt = (
        "Distill the key learning from this interaction, return pattern, rule, and supporting notes.\n"
        f"Problem:\n{problem}\nSolution:\n{solution}\nScore:{quality}\n"
    )
    result = orchestrator.request(
        "distill", prompt, "", quality, phase_policy=phase_policy
    )
    response = result.response
    return {
        "pattern": response.get("pattern", "rule_of_thumb"),
        "rule": response.get("rule", response.get("summary", "Use slicing for reversal.")),
        "quality": float(response.get("score", quality)),
        "notes": response.get("notes", response.get("metadata", {}).get("summary", "")),
    }


class SyncFieldState:
    def __init__(self, path: Path, base_metrics: Mapping[str, float]) -> None:
        self._path = path
        self.metrics = self._load(base_metrics)

    def _load(self, base: Mapping[str, float]) -> Dict[str, float]:
        if self._path.exists():
            try:
                stored = json.loads(self._path.read_text(encoding="utf-8"))
                base_copy = dict(base)
                base_copy.update({k: float(v) for k, v in stored.items()})
                return base_copy
            except Exception:
                logger.debug("Failed to load existing syncfield state, resetting to base.")
        return dict(base)

    def persist(self) -> None:
        self._path.write_text(json.dumps(self.metrics, indent=2), encoding="utf-8")

    def apply(self, quality: float) -> Dict[str, float]:
        stability_delta = (quality - 0.5) * 0.2
        latency_delta = -0.05 * (quality - 0.5)
        coherence_delta = (quality - 0.5) * 0.12
        error_delta = -0.03 * (quality - 0.5)
        sync_sigma_delta = -0.02 * (quality - 0.5)
        updated = {
            "stability": min(1.0, max(0.0, self.metrics.get("stability", 0.5) + stability_delta)),
            "latency_score": min(1.0, max(0.0, self.metrics.get("latency_score", 0.5) + latency_delta)),
            "coherence": min(1.0, max(0.0, self.metrics.get("coherence", 0.5) + coherence_delta)),
            "error_rate": max(0.0, self.metrics.get("error_rate", 0.0) + error_delta),
            "sync_sigma": max(0.0, self.metrics.get("sync_sigma", 0.0) + sync_sigma_delta),
        }
        self.metrics = updated
        self.persist()
        logger.info("SyncField updated %s", self.metrics)
        return self.metrics


def validate_law_schema(delta: Dict[str, Any]) -> None:
    required = {"timestamp", "pattern", "rule", "quality"}
    missing = required - delta.keys()
    if missing:
        raise ValueError(f"Delta missing required keys: {missing}")


def append_law(delta: Dict[str, Any], sync_metrics: Dict[str, float]) -> Dict[str, Any]:
    validate_law_schema(delta)
    law_id = delta.get("law_id") or f"law-{uuid.uuid4().hex[:8]}"
    law_entry = {
        "law_id": law_id,
        "timestamp": delta["timestamp"],
        "pattern": delta["pattern"],
        "rule": delta["rule"],
        "quality": delta["quality"],
        "notes": delta.get("notes", ""),
        "type": delta.get("type", "distilled"),
        "source": delta.get("source", "day2_loop"),
        "syncfield_metrics": sync_metrics,
    }
    if LAW_HISTORY_PATH.exists():
        history = json.loads(LAW_HISTORY_PATH.read_text(encoding="utf-8"))
    else:
        history = []
    history.append(law_entry)
    LAW_HISTORY_PATH.write_text(json.dumps(history, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Appended law %s", law_id)
    return law_entry


@dataclass(frozen=True)
class Day2LoopResult:
    law_entry: Dict[str, Any]
    sync_metrics: Dict[str, float]
    phase_policy: Dict[str, Any]


def run_day2_loop(phase_policy: Optional[Dict[str, Any]] = None) -> Day2LoopResult:
    registry = MiniRegistry.load(MINI_REGISTRY_PATH)
    orchestrator = MiniOrchestrator(registry)
    sync_state = SyncFieldState(SYNCFIELD_PATH, {"stability": 0.5, "latency_score": 0.5, "coherence": 0.5, "error_rate": 0.0, "sync_sigma": 0.0})

    policy = phase_policy or {}
    problem = generate_problem(orchestrator, policy)
    solution = solve_problem(problem, orchestrator, policy)
    score = evaluate(problem, solution, orchestrator, policy)
    delta = distill_experience(problem, solution, score, orchestrator, policy)
    delta["timestamp"] = datetime.now(timezone.utc).isoformat()
    delta["quality"] = max(0.0, min(1.0, float(delta.get("quality", score))))
    sync_metrics = sync_state.apply(delta["quality"])
    law_entry = append_law(delta, sync_metrics)
    logger.info("Day2 loop finished, score=%.2f", delta["quality"])
    return Day2LoopResult(law_entry=law_entry, sync_metrics=sync_metrics, phase_policy=policy)


if __name__ == "__main__":
    run_day2_loop()
