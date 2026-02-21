"""Fusion engine for Concept-Digger drafts."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List


def fuse_drafts(drafts: List[Dict[str, Any]]) -> Dict[str, Any]:
    structure = next((d for d in drafts if d.get("view") == "structure"), {})
    causal = next((d for d in drafts if d.get("view") == "causal"), {})
    phenomenon = next((d for d in drafts if d.get("view") == "phenomenon"), {})

    metrics = [d.get("metrics", {}) for d in drafts]
    if metrics:
        confidence = sum(float(m.get("consistency", 0.0)) for m in metrics) / len(metrics)
    else:
        confidence = 0.0

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "essence": "structure_causal_phenomenon_core",
        "structure": structure.get("draft", {}),
        "causal_model": causal.get("draft", {}),
        "grounded_examples": phenomenon.get("draft", {}).get("phenomena", []),
        "confidence": round(confidence, 6),
        "draft_count": len(drafts),
    }
