"""Pattern detector for Gen-5 law extraction.

Analyzes 3-cycle sliding windows to detect structural patterns
that lead to API elimination.
"""

import json
from typing import Any, Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from pathlib import Path


class PatternDetector:
    """Detects structural patterns in API disappear candidates."""

    def __init__(self, window_size: int = 3):
        self.window_size = window_size
        self.pattern_history = []

    def analyze_candidates(
        self, api_disappear_candidates: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Analyze API disappear candidates for patterns.
        
        Returns list of detected patterns with:
        - redundancy_gradient: ↑/↓/flat
        - structural_delta_direction: +/- 
        - token_reduction_direction: compress/expand
        - evidence_count: number of cycles supporting pattern
        - confidence: 0.0-1.0
        """
        if len(api_disappear_candidates) < self.window_size:
            return []

        patterns = []
        
        # Sliding window analysis
        for i in range(len(api_disappear_candidates) - self.window_size + 1):
            window = api_disappear_candidates[i : i + self.window_size]
            pattern = self._analyze_window(window)
            if pattern:
                patterns.append(pattern)
                self.pattern_history.append(pattern)
        
        return patterns

    def _analyze_window(self, window: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Analyze a 3-cycle window for patterns."""
        if len(window) < 2:
            return None

        # Extract metrics
        redundancies = [c.get("redundancy", 1.0) for c in window]
        deltas = [c.get("delta_flow", 0.0) for c in window]
        timestamps = [c.get("timestamp", "") for c in window]

        # Calculate gradients
        redundancy_gradient = self._calculate_gradient(redundancies)
        delta_gradient = self._calculate_gradient(deltas)

        # Determine direction
        if redundancy_gradient > 0.05:
            redundancy_dir = "↑"
        elif redundancy_gradient < -0.05:
            redundancy_dir = "↓"
        else:
            redundancy_dir = "flat"

        structural_delta_dir = "+" if delta_gradient > 0.02 else "-"

        # Confidence based on consistency
        confidence = self._calculate_confidence(window)

        return {
            "pattern_id": f"pat_{len(self.pattern_history)}",
            "type": f"api_eliminate_{redundancy_dir}_{structural_delta_dir}",
            "redundancy_gradient": redundancy_gradient,
            "redundancy_direction": redundancy_dir,
            "structural_delta_direction": structural_delta_dir,
            "evidence_cycles": timestamps,
            "confidence": confidence,
            "detected_at": datetime.now().isoformat(),
        }

    def _calculate_gradient(self, values: List[float]) -> float:
        """Calculate gradient (slope) of values."""
        if len(values) < 2:
            return 0.0
        
        total_change = values[-1] - values[0]
        return total_change / (len(values) - 1)

    def _calculate_confidence(self, window: List[Dict[str, Any]]) -> float:
        """Calculate confidence of detected pattern.
        
        Higher confidence if:
        - Consistent direction
        - High delta_flow values
        - Low variance in redundancy
        """
        redundancies = [c.get("redundancy", 1.0) for c in window]
        deltas = [c.get("delta_flow", 0.0) for c in window]

        # Base confidence on delta consistency
        delta_variance = self._calculate_variance(deltas)
        delta_base = max(0.0, 1.0 - delta_variance)

        # Boost if high delta
        delta_mean = sum(deltas) / len(deltas)
        delta_boost = min(delta_mean / 0.25, 1.0)  # normalized to 0.25

        # Redundancy pattern consistency
        redundancy_variance = self._calculate_variance(redundancies)
        redundancy_consistency = max(0.0, 1.0 - redundancy_variance)

        confidence = (delta_base * 0.4 + delta_boost * 0.3 + redundancy_consistency * 0.3)
        return min(confidence, 1.0)

    def _calculate_variance(self, values: List[float]) -> float:
        """Calculate normalized variance (0-1)."""
        if len(values) < 2:
            return 0.0
        
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        std_dev = variance ** 0.5
        
        # Normalize to 0-1 (max expected std_dev = 0.3)
        normalized = min(std_dev / 0.3, 1.0)
        return normalized

    def get_top_patterns(self, count: int = 3) -> List[Dict[str, Any]]:
        """Get top N patterns by confidence."""
        sorted_patterns = sorted(
            self.pattern_history,
            key=lambda p: p.get("confidence", 0.0),
            reverse=True
        )
        return sorted_patterns[:count]
