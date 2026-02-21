from __future__ import annotations

from pathlib import Path

LEARNING_DIR = Path(__file__).resolve().parent
LEARNING_STATE_PATH = LEARNING_DIR.parent / "nostall_os" / "state" / "learning_state.json"
LEARNING_LOG_PATH = LEARNING_DIR.parent / "logs" / "persona_learning.jsonl"

LEARNING_ENABLED = False
LEARNING_DRY_RUN = True
LEARNING_ALPHA = 0.05
LEARNING_GOOD_STREAK_N = 2
LEARNING_STABILITY_EPS = 0.05
LEARNING_PROGRESS_EPS = 0.05
