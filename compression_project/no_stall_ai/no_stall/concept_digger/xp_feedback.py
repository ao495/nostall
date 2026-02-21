"""XP feedback logger for Concept-Digger."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict


def append_xp(path: Path, concept: Dict[str, Any], evaluation: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "essence": concept.get("essence", "unknown"),
        "confidence": concept.get("confidence", 0.0),
        "quality_score": evaluation.get("quality_score", 0.0),
        "status": evaluation.get("status", "observe"),
    }
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
