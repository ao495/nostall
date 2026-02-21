"""Local model farm orchestration for NoStall."""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

BASE_DIR = Path("C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os")
LOCAL_MODELS_DIR = BASE_DIR / "local_models"
CANDIDATE_DIR = LOCAL_MODELS_DIR / "candidate"
ACTIVE_DIR = LOCAL_MODELS_DIR / "active"
ARCHIVED_DIR = LOCAL_MODELS_DIR / "archived"
STATE_PATH = BASE_DIR / "state" / "learning_state.json"


@dataclass
class ModelSpec:
    name: str
    description: str
    entry: str
    tags: List[str]
    strengths: List[str]
    context_window: int

    @classmethod
    def from_json(cls, path: Path) -> Optional["ModelSpec"]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        return cls(
            name=str(payload.get("name") or path.stem),
            description=str(payload.get("description") or ""),
            entry=str(payload.get("entry") or ""),
            tags=list(payload.get("tags") or []),
            strengths=list(payload.get("strengths") or []),
            context_window=int(payload.get("context_window") or payload.get("max_context") or 4096),
        )


def ensure_model_dirs() -> None:
    for path in (CANDIDATE_DIR, ACTIVE_DIR, ARCHIVED_DIR):
        path.mkdir(parents=True, exist_ok=True)


def list_candidate_specs() -> Iterable[Tuple[ModelSpec, Path]]:
    ensure_model_dirs()
    for spec_file in sorted(CANDIDATE_DIR.glob("**/*.json")):
        spec = ModelSpec.from_json(spec_file)
        if spec:
            yield spec, spec_file


def load_learning_state() -> Dict[str, object]:
    try:
        if STATE_PATH.exists():
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def save_learning_state(state: Dict[str, object]) -> None:
    try:
        STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
        STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def score_model(spec: ModelSpec, baseline: Dict[str, float]) -> Dict[str, float]:
    """Return axis scores based on strengths and baseline modifiers."""
    base_score = 0.2 + 0.1 * len(spec.strengths)
    axis_scores = {}
    for axis in ("logic", "creativity", "accuracy", "stability", "drift"):
        bias = baseline.get(axis, 0.0)
        axis_scores[axis] = min(1.0, max(0.0, base_score + bias))
    axis_scores["confidence"] = min(1.0, base_score + 0.2)
    return axis_scores


def ranking_score(axis_scores: Dict[str, float]) -> float:
    return sum(axis_scores.get(axis, 0.0) for axis in ("logic", "accuracy", "stability")) / 3.0


def adopt_model(spec_path: Path, target_dir: Path) -> Path:
    ensure_model_dirs()
    dest = target_dir / spec_path.name
    if dest.exists():
        dest.unlink()
    try:
        shutil.move(str(spec_path), dest)
    except Exception:
        shutil.copy(spec_path, dest)
    return dest


def run_model_farm_cycle(state: Dict[str, object]) -> List[Dict[str, object]]:
    """Evaluate candidate models, update learning_state, and return reports."""
    baseline = state.get("model_farm", {}).get("baseline", {})
    reports = []
    for spec, path in list_candidate_specs():
        axis_scores = score_model(spec, baseline)
        score = ranking_score(axis_scores)
        recommended = score >= 0.65
        mini_scores = {
            "clarify": axis_scores.get("logic", 0.0),
            "navigator": axis_scores.get("drift", 0.0),
            "critic": axis_scores.get("accuracy", 0.0),
            "creative": axis_scores.get("creativity", 0.0),
            "stability": axis_scores.get("stability", 0.0),
        }
        pred_error = {
            "pred": round(max(0.0, 1.0 - axis_scores.get("accuracy", 0.0)), 3),
            "pred_eq": round(max(0.0, 1.0 - axis_scores.get("stability", 0.0)), 3),
            "pred_eq2": round(max(0.0, 1.0 - axis_scores.get("creative", 0.0)), 3),
        }
        reasons = []
        for axis, value in axis_scores.items():
            if value >= 0.8:
                reasons.append(f"{axis}_high")
            elif value <= 0.5:
                reasons.append(f"{axis}_low")
        payload = {
            "model": spec.name,
            "score": score,
            "axis": axis_scores,
            "mini_scores": mini_scores,
            "pred_error": pred_error,
            "entry": spec.entry,
            "recommended": recommended,
            "tags": spec.tags,
            "strengths": spec.strengths,
            "reason": reasons,
        }
        reports.append(payload)
        if recommended:
            adopt_model(path, ACTIVE_DIR)
        else:
            adopt_model(path, ARCHIVED_DIR)

    farm_state = state.setdefault("model_farm", {})
    farm_state["last_scan"] = [report["model"] for report in reports]
    farm_state["reports"] = (farm_state.get("reports") or [])[-30:] + reports
    save_learning_state(state)
    return reports


def recommend_active_model() -> Optional[str]:
    ensure_model_dirs()
    active_specs = list(ACTIVE_DIR.glob("*.json"))
    if not active_specs:
        return None
    try:
        return active_specs[0].stem
    except Exception:
        return None
