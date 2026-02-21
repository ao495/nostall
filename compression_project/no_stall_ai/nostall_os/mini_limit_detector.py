"""Detect Mini-limit and persist detection events for NoStall."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class MiniLimitDetector:
    HISTORY_LIMIT = 40
    COORDINATION_THRESHOLD = 0.45
    DRIFT_THRESHOLD = 0.15
    SIGMA_THRESHOLD = 0.12
    SUCCESS_DROP_THRESHOLD = -0.2

    def __init__(self, state_root: Optional[Union[str, Path]] = None) -> None:
        if state_root:
            self.state_dir = Path(state_root)
        else:
            self.state_dir = Path(__file__).resolve().parent / "state"
        self.history_path = self.state_dir / "mini_limit.json"

    def _ensure_state_dir(self) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def _load_history(self) -> List[Dict[str, Any]]:
        if not self.history_path.exists():
            return []
        try:
            raw = json.loads(self.history_path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
        except Exception:
            pass
        return []

    def _save_history(self, history: List[Dict[str, Any]]) -> None:
        self._ensure_state_dir()
        self.history_path.write_text(
            json.dumps(history[-self.HISTORY_LIMIT :], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def record_limit_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        """Append a detection event to the persistent history."""
        entry = {"timestamp": datetime.now().isoformat(), **event}
        history = self._load_history()
        history.append(entry)
        self._save_history(history)
        return entry

    def latest_limit_event(self) -> Dict[str, Any]:
        history = self._load_history()
        if not history:
            return {}
        return history[-1]

    def should_limit(self, min_signals: int = 3) -> bool:
        latest = self.latest_limit_event()
        return bool(latest) and int(latest.get("signal_count", 0)) >= min_signals
